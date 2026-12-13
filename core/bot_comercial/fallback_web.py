"""Fallback de contexto web para Nat (Crossref, DuckDuckGo, Wikipedia)."""
from __future__ import annotations

import json
import logging
import re
from html import unescape
from urllib.parse import quote_plus

from django.conf import settings

import requests

from core.bot_comercial.fallback import _normalizar_consulta_web

logger = logging.getLogger(__name__)

_ERRORES_WEB = (requests.RequestException, ValueError, KeyError, TypeError, json.JSONDecodeError)


def _agregar_fuentes_crossref_ddg(
    query_base: str,
    max_fuentes: int,
    timeout: float,
    vistos: set,
    fuentes: list,
) -> None:
    import requests

    # 1) Base académica abierta (Crossref) como aproximación a literatura técnica.
    try:
        r = requests.get(
            'https://api.crossref.org/works',
            params={
                'query': query_base,
                'rows': max_fuentes,
                'sort': 'relevance',
                'order': 'desc',
                'select': 'title,container-title,published-print,published-online,created,DOI,URL,abstract',
            },
            timeout=timeout,
            headers={'User-Agent': 'eki-bot-comercial/1.0'},
        )
        r.raise_for_status()
        payload = r.json() or {}
        for item in (payload.get('message') or {}).get('items', [])[:max_fuentes]:
            titulo = ((item.get('title') or [''])[0] or '').strip()
            if not titulo:
                continue

            anio = ''
            for k in ['published-print', 'published-online', 'created']:
                dp = ((item.get(k) or {}).get('date-parts') or [])
                if dp and dp[0]:
                    anio = str(dp[0][0])
                    break

            revista = ((item.get('container-title') or [''])[0] or '').strip()
            doi = (item.get('DOI') or '').strip()
            url = (item.get('URL') or '').strip()
            resumen = re.sub(r'<[^>]+>', ' ', unescape((item.get('abstract') or '').strip()))
            resumen = re.sub(r'\s+', ' ', resumen).strip()[:280]

            clave = (titulo.lower(), url.lower())
            if clave in vistos:
                continue
            vistos.add(clave)

            fuentes.append({
                'origen': 'Academico/Crossref',
                'titulo': titulo,
                'resumen': resumen or f"Referencia técnica {anio or ''} {revista}".strip(),
                'url': url or (f"https://doi.org/{doi}" if doi else ''),
            })
    except _ERRORES_WEB as e:
        logger.info("🌐 Fallback académico no disponible: %s", e)

    # 2) Internet general: DuckDuckGo Instant Answer.
    try:
        r = requests.get(
            'https://api.duckduckgo.com/',
            params={
                'q': f"{query_base} manejo agronomico",
                'format': 'json',
                'no_html': 1,
                'skip_disambig': 1,
            },
            timeout=timeout,
            headers={'User-Agent': 'eki-bot-comercial/1.0'},
        )
        r.raise_for_status()
        data = r.json() or {}

        if data.get('AbstractText') and data.get('AbstractURL'):
            titulo_abs = (data.get('Heading') or 'Resumen web técnico').strip()
            clave = (titulo_abs.lower(), (data.get('AbstractURL') or '').lower())
            if clave not in vistos:
                vistos.add(clave)
                fuentes.append({
                    'origen': 'Internet/DuckDuckGo',
                    'titulo': titulo_abs,
                    'resumen': str(data.get('AbstractText') or '').strip()[:280],
                    'url': str(data.get('AbstractURL') or '').strip(),
                })

        def _iter_topics(items):
            for it in items or []:
                if isinstance(it, dict) and 'Text' in it and 'FirstURL' in it:
                    yield it
                for sub in (it.get('Topics') if isinstance(it, dict) else []) or []:
                    if isinstance(sub, dict) and 'Text' in sub and 'FirstURL' in sub:
                        yield sub

        for it in _iter_topics(data.get('RelatedTopics')):
            titulo = str(it.get('Text') or '').strip()
            url = str(it.get('FirstURL') or '').strip()
            if not titulo or not url:
                continue
            clave = (titulo.lower(), url.lower())
            if clave in vistos:
                continue
            vistos.add(clave)
            fuentes.append({
                'origen': 'Internet/DuckDuckGo',
                'titulo': titulo[:160],
                'resumen': titulo[:280],
                'url': url,
            })
            if len(fuentes) >= max_fuentes * 2:
                break
    except _ERRORES_WEB as e:
        logger.info("🌐 Fallback internet no disponible: %s", e)


def _agregar_fuentes_wikipedia(
    query_base: str,
    max_fuentes: int,
    timeout: float,
    vistos: set,
    fuentes: list,
) -> None:
    import requests

    try:
        r = requests.get(
            'https://es.wikipedia.org/w/api.php',
            params={
                'action': 'query',
                'list': 'search',
                'srsearch': f"{query_base} agricultura",
                'srlimit': max_fuentes,
                'format': 'json',
                'utf8': 1,
            },
            timeout=timeout,
            headers={'User-Agent': 'eki-bot-comercial/1.0'},
        )
        r.raise_for_status()
        data = r.json() or {}
        for item in ((data.get('query') or {}).get('search') or []):
            titulo = str(item.get('title') or '').strip()
            snippet = re.sub(r'<[^>]+>', ' ', unescape(str(item.get('snippet') or '')))
            snippet = re.sub(r'\s+', ' ', snippet).strip()[:280]
            if not titulo:
                continue
            url = f"https://es.wikipedia.org/wiki/{quote_plus(titulo.replace(' ', '_'))}"
            clave = (titulo.lower(), url.lower())
            if clave in vistos:
                continue
            vistos.add(clave)
            fuentes.append({
                'origen': 'Internet/Wikipedia',
                'titulo': titulo,
                'resumen': snippet or 'Referencia general de agricultura.',
                'url': url,
            })
            if len(fuentes) >= max_fuentes * 2:
                break
    except _ERRORES_WEB as e:
        logger.info("🌐 Fallback Wikipedia no disponible: %s", e)


def _contexto_fallback_web_agro(pregunta: str, max_chars: int = 1800) -> str:
    """Busca referencias externas cuando aún no hay contexto RAG suficiente."""
    if not bool(getattr(settings, 'BOT_COMERCIAL_WEB_FALLBACK_ENABLED', True)):
        return ""

    try:
        timeout = float(getattr(settings, 'BOT_COMERCIAL_WEB_FALLBACK_TIMEOUT', 6.0) or 6.0)
    except (TypeError, ValueError):
        timeout = 6.0
    try:
        max_fuentes = int(getattr(settings, 'BOT_COMERCIAL_WEB_FALLBACK_MAX_FUENTES', 4) or 4)
    except (TypeError, ValueError):
        max_fuentes = 4

    query_base = _normalizar_consulta_web(pregunta)
    if not query_base:
        return ""

    fuentes = []
    vistos = set()

    _agregar_fuentes_crossref_ddg(query_base, max_fuentes, timeout, vistos, fuentes)
    if len(fuentes) < max_fuentes:
        _agregar_fuentes_wikipedia(query_base, max_fuentes, timeout, vistos, fuentes)

    if not fuentes:
        return ""

    bloques = []
    chars_total = 0
    for idx, f in enumerate(fuentes[: max_fuentes * 2], start=1):
        bloque = (
            f"[Fuente externa {idx} | {f['origen']}]\n"
            f"{f['titulo']}\n"
            f"{f['resumen']}\n"
            f"URL: {f['url'] or 'N/D'}"
        )
        if chars_total + len(bloque) > max_chars:
            break
        bloques.append(bloque)
        chars_total += len(bloque)

    if not bloques:
        return ""

    return (
        "\n\n🌐 INFORMACION COMPLEMENTARIA DE WEB (solo si la oficial de eki no alcanza):\n"
        + "\n---\n".join(bloques)
        + "\n\n⚠️ Si hay información oficial de eki, esa SIEMPRE tiene prioridad sobre estas fuentes externas."
    )