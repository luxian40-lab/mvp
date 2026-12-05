"""Orquestador y helpers del webhook Nat / bot comercial.

Extraido de core.views para reducir el monolito. Las vistas re-exportan
estas funciones para no romper imports existentes.
"""
from __future__ import annotations

import logging
import os
import re
import tempfile
from contextvars import ContextVar
from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone

logger = logging.getLogger(__name__)

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)

_NAT_RESPUESTA: ContextVar[str] = ContextVar('nat_respuesta', default='')
_NAT_SIN_PREGUNTA: ContextVar[bool] = ContextVar('nat_sin_pregunta', default=False)


def _call_with_timeout(func, timeout_sec: int, label: str = 'op'):
    """Evita que Chroma/LLM bloqueen el worker Celery hasta SIGKILL.

    IMPORTANTE: no usar ``with ThreadPoolExecutor`` — en timeout hace shutdown(wait=True)
    y el worker queda colgado 240s+ igual que sin timeout (bug visto en prod).
    """
    import concurrent.futures

    if timeout_sec <= 0:
        return func()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = pool.submit(func)
    try:
        return fut.result(timeout=timeout_sec)
    except concurrent.futures.TimeoutError:
        logger.warning('Nat %s: timeout %ss — se usa fallback (thread huérfano)', label, timeout_sec)
        return None
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


from core.models import Cliente, WhatsappLog
from core.canal.envios import enviar_whatsapp_twilio


def _registrar_estado_twilio_callback(post_data):
    from core.views.twilio_transporte import _registrar_estado_twilio_callback as _impl

    return _impl(post_data)


def _transcribir_audio_twilio(media_url, media_type='audio/ogg'):
    from core.views.audio import _transcribir_audio_twilio as _impl

    return _impl(media_url, media_type=media_type)

def _bot_comercial_sin_contexto_natural(pregunta: str, cliente=None) -> str:
    """Respuestas cuando aún no hay contexto RAG suficiente (tono formal agrónomo)."""
    from core.agentes.nati import obtener_nombre_bot

    nombre = obtener_nombre_bot(cliente)
    q = (pregunta or '').strip().lower()

    saludos = {'hola', 'buenas', 'buenos dias', 'buen día', 'buenas tardes', 'buenas noches', 'hey'}
    if q in saludos or any(s in q for s in ['hola', 'buenas', 'buen dia', 'buen día']):
        return (
            f"Buenos días. Soy {nombre}, agrónoma virtual de eki.\n\n"
            "Le acompaño en manejo técnico de su cultivo y, si usted lo solicita, "
            "en orientación de catálogo con base en información oficial.\n\n"
            "Indíqueme, por favor, su cultivo y qué necesita resolver."
        )

    if 'gulupa' in q or 'gulupa' in q:
        return (
            "Perfecto, trabajemos *gulupa*.\n\n"
            "Puedo orientarle en suelo, pH, altitud, nutrición y manejo sanitario "
            "con la información técnica disponible.\n\n"
            "Para una respuesta precisa, indíqueme el punto puntual que desea resolver primero."
        )

    return (
        "Entendido. Vamos a resolverlo de forma técnica y práctica.\n\n"
        "Indíqueme cultivo y objetivo puntual (suelo, nutrición, plaga o enfermedad) "
        "y le responderé con base en la información oficial disponible."
    )


def _extraer_texto_archivo_simple(ruta_archivo: str, *, xlsx_max_rows=None) -> str:
    """Extracción liviana de texto para fallback cuando RAG vectorial no retorna contexto.

    xlsx_max_rows: en Excel limita filas extraídas (evita bloquear Gunicorn con hojas enormes).
    """
    import os

    ext = os.path.splitext(ruta_archivo)[1].lower()
    try:
        if ext == '.txt':
            with open(ruta_archivo, 'r', encoding='utf-8', errors='ignore') as f:
                t = f.read()
                return t[:120000]
        if ext == '.pdf':
            from PyPDF2 import PdfReader

            reader = PdfReader(ruta_archivo)
            parts = []
            for i, p in enumerate(reader.pages):
                if i >= 45:
                    break
                parts.append(p.extract_text() or "")
            return "\n".join(parts)[:120000]
        if ext == '.docx':
            from docx import Document

            doc = Document(ruta_archivo)
            return "\n".join(p.text for p in doc.paragraphs)[:80000]
        if ext in ('.xlsx', '.xlsm'):
            from core.agentes.rag_eki_multitenant import RAGClienteCurso

            mr = xlsx_max_rows if xlsx_max_rows is not None else None
            return (RAGClienteCurso._extraer_xlsx(ruta_archivo, max_rows=mr) or '').strip()[:120000]
    except (OSError, ImportError, ValueError, KeyError, TypeError):
        logger.exception('nat_extraer_texto_archivo_fail ext=%s', ext)
        return ""
    return ""


def _contexto_fallback_desde_documentos(
    cliente_ids: list,
    pregunta: str,
    max_chars: int = 1800,
    *,
    max_docs: int = 8,
    xlsx_max_rows: int | None = 3200,
) -> str:
    """Fallback semántico simple sobre documentos indexados para evitar respuestas vacías."""
    from django.db.models import Q
    from core.models import DocumentoRAGComercial
    import re

    tokens = [t for t in re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]{3,}", (pregunta or '').lower())][:12]

    p_q = (pregunta or '').lower()
    consulta_catalogo = bool(
        re.search(
            r'precio|precios|cotiz|lista|tarifa|valor|cu[aá]nto|cuesta|insumo|producto|'
            r'cat[aá]logo|bulto|arroba|\bkg\b|kilo|dosis|paquete|mezcla|fertil|herbic|fungic',
            p_q,
        )
    )

    base_qs = DocumentoRAGComercial.objects.filter(estado='indexado').filter(
        Q(cliente_id__in=cliente_ids) | Q(cliente__isnull=True)
    )
    if consulta_catalogo:
        from django.db.models import Case, IntegerField, When

        qs = base_qs.annotate(
            _catprio=Case(
                When(cliente__isnull=True, then=0),
                default=1,
                output_field=IntegerField(),
            )
        ).order_by('_catprio', '-fecha_indexado', '-fecha_subida')[: max(4, max_docs + 4)]
    else:
        qs = base_qs.order_by('-fecha_indexado', '-fecha_subida')[: max(4, max_docs + 2)]

    fragmentos = []
    chars_total = 0
    docs_procesados = 0
    ya_extracto_general = False
    for doc in qs:
        if docs_procesados >= max_docs:
            break
        try:
            ruta = doc.archivo.path
        except (OSError, ValueError, AttributeError):
            ruta = doc._descargar_temp()
        if not ruta:
            continue

        texto = _extraer_texto_archivo_simple(ruta, xlsx_max_rows=xlsx_max_rows)
        docs_procesados += 1
        if not texto:
            continue

        texto_norm = texto.lower()
        score = sum(1 for tk in tokens if tk in texto_norm)
        usar_extracto_inicial = (
            consulta_catalogo
            and doc.cliente_id is None
            and score <= 0
            and not ya_extracto_general
        )
        if score <= 0 and tokens and not usar_extracto_inicial:
            continue

        pos = 0
        if score > 0:
            for tk in tokens:
                p = texto_norm.find(tk)
                if p >= 0:
                    pos = p
                    break
        if usar_extracto_inicial:
            ini, fin = 0, min(len(texto), 1600)
            ya_extracto_general = True
        else:
            ini = max(0, pos - 260)
            fin = min(len(texto), pos + 640)
        snippet = texto[ini:fin].strip().replace('\x00', ' ')
        if not snippet:
            continue

        bloque = f"[Fuente: {doc.nombre}]\n{snippet}"
        if chars_total + len(bloque) > max_chars:
            break
        fragmentos.append(bloque)
        chars_total += len(bloque)

    if not fragmentos:
        return ""

    return (
        "\n\n📚 CONTEXTO DOCUMENTAL (fallback por archivo indexado):\n"
        + "\n---\n".join(fragmentos)
        + "\n\n⚠️ Usa esta información como base técnica prioritaria."
    )


def _normalizar_consulta_web(pregunta: str) -> str:
    """Normaliza consulta para búsquedas web/académicas de respaldo."""
    import re

    tokens = re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]{3,}", (pregunta or '').lower())
    stop = {
        'para', 'como', 'donde', 'cuando', 'cuanto', 'cuantos', 'cual', 'cuales',
        'tengo', 'necesito', 'quiero', 'sobre', 'desde', 'hasta', 'entre', 'esta',
        'este', 'estos', 'estas', 'porque', 'favor', 'hola', 'buenas', 'dias',
        'tarde', 'noche', 'gracias', 'cultivo', 'agricola', 'agricultura',
    }
    claves = [t for t in tokens if t not in stop]
    if not claves:
        return (pregunta or '').strip()[:120]
    return ' '.join(claves[:10]).strip()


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

    import json
    import re
    from html import unescape
    from urllib.parse import quote_plus

    import requests

    fuentes = []
    _errores_web = (requests.RequestException, ValueError, KeyError, TypeError, json.JSONDecodeError)
    vistos = set()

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
    except _errores_web as e:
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
    except _errores_web as e:
        logger.info("🌐 Fallback internet no disponible: %s", e)

    # 3) Respaldo Wikipedia ES cuando no hay suficiente info externa.
    if len(fuentes) < max_fuentes:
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
        except _errores_web as e:
            logger.info("🌐 Fallback Wikipedia no disponible: %s", e)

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


def _bot_comercial_respuesta_sin_llm(
    pregunta: str,
    contexto_rag: str,
    contexto_web: str = '',
    cliente=None,
) -> str:
    """Respuesta degradada: reglas + texto RAG/web, sin llamar al LLM."""
    contexto_base = contexto_rag or contexto_web
    tiene_rag = bool(contexto_rag)
    if not contexto_base:
        return _bot_comercial_sin_contexto_natural(pregunta, cliente=cliente)

    if tiene_rag:
        encabezado = "Con base en la información oficial de eki:"
        cierre = "Si aplica cotización, compárteme cantidad, municipio y cultivo."
    else:
        encabezado = (
            "Aún no tengo información oficial de eki suficiente para resolver eso. "
            "Le comparto un respaldo técnico general:"
        )
        cierre = (
            "Si ya tiene ficha técnica o precios del producto, le pido que los hagamos "
            "llegar al equipo de eki para darle una recomendación exacta por cultivo y necesidad."
        )

    return (
        f"{encabezado}\n\n"
        f"{contexto_base[:1200]}\n\n"
        f"{cierre}"
    )


def _emit_kill_switch_evento(pregunta: str, respuesta: str, cliente=None) -> None:
    try:
        from core.agentes.eki_ia_kill_switch import motivo_kill_switch
        from core.agentes.eventos_ia import emit_evento
        from core.models import EventoIA

        motivo = motivo_kill_switch(cliente=cliente)
        emit_evento(
            EventoIA.TIPO_IA_AGENT_TRIGGERED,
            cliente=cliente,
            agente='eki.ia',
            canal='whatsapp_comercial',
            regla_aplicada=motivo,
            modelo='',
            latencia_ms=0,
            input_preview=pregunta,
            output_preview=respuesta,
            metadata={
                'kill_switch': True,
                'llm_llamado': False,
            },
        )
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_emit_kill_switch_fail')


def _perfil_para_nat(telefono: str) -> str:
    from core.lineas.principal.contexto_asesoria import bloque_perfil

    perfil = bloque_perfil(telefono)
    if not _NAT_SIN_PREGUNTA.get():
        return perfil
    from core.lineas.principal.ficha_negocio import SIN_PREGUNTA_FINAL

    return '\n\n'.join(x for x in (perfil, SIN_PREGUNTA_FINAL) if x)


def _completar_nat(client, modelo, messages, max_out, temperatura, cliente_id):
    """Llama al modelo anotando el costo a la org; el contexto de cobro no sobrevive a la llamada."""
    from core.agentes.openai_compat import completar_chat, contexto_uso_llm
    from core.agentes.presupuesto_llm import modelo_segun_presupuesto

    token_uso = contexto_uso_llm(cliente_id=cliente_id, agente='nati')
    try:
        modelo = modelo_segun_presupuesto(modelo, cliente_id)
        texto = completar_chat(client, modelo, messages, max_out, temperatura)
        _NAT_RESPUESTA.set(texto or '')
        return modelo, texto
    finally:
        token_uso.var.reset(token_uso)


def _bot_comercial_respuesta_catalogo(
    pregunta: str,
    contexto_rag: str,
    diagnostico_vision: str = '',
    contexto_web: str = '',
    historial_chat: str = '',
    cliente=None,
    sesion_comercial=None,
    bloque_contexto_agro: str = '',
    routing=None,
    rag_chunks=None,
    ctx_agro=None,
    agrosavia_meta=None,
) -> str:
    """Genera respuesta técnica/comercial estricta basada en contexto RAG (sin alucinaciones).

    Si se pasa `cliente` (instancia de `core.Cliente`), se usa su `system_prompt_extra`
    y `nombre_bot` para personalizar la identidad de Nat.
    """
    from core.agentes.eki_ia_kill_switch import eki_ia_llm_kill_activo

    api_key = getattr(settings, 'OPENAI_API_KEY', '')
    kill = eki_ia_llm_kill_activo(cliente=cliente)
    if kill or not api_key:
        texto = _bot_comercial_respuesta_sin_llm(
            pregunta, contexto_rag, contexto_web=contexto_web, cliente=cliente,
        )
        if kill:
            _emit_kill_switch_evento(pregunta, texto, cliente=cliente)
        return texto

    try:
        from core.agentes.nati import armar_instruccion_modo, armar_messages_para_openai, armar_system_prompt
        from core.agentes.nat_router import decidir_routing_nat
        from core.agentes.openai_compat import cliente_openai
        import time
        inicio = time.time()
        client = cliente_openai(api_key)

        if routing is None:
            routing = decidir_routing_nat(
                pregunta,
                rag_chunks=rag_chunks or [],
                tiene_rag_texto=bool(contexto_rag),
                contexto_rag_chars=len(contexto_rag or ''),
                ctx_agro=ctx_agro,
                diagnostico_vision=diagnostico_vision,
            )

        system_prompt = armar_system_prompt(cliente=cliente)
        from core.agentes.sandbox_agentes import IDENTIDAD_AGRONOMO_LINEA, agronomo_sin_nombre_activo

        if agronomo_sin_nombre_activo():
            system_prompt = f"{system_prompt}\n\n{IDENTIDAD_AGRONOMO_LINEA}"
        bloque_agro = (bloque_contexto_agro or '').strip()
        bloque_ctx_prompt = (
            f"CONTEXTO AGRONÓMICO DEL PRODUCTOR (estructurado):\n{bloque_agro}\n\n"
            if bloque_agro else ''
        )
        try:
            from core.analitica.clima_open_meteo import obtener_bloque_clima_para_nat

            bloque_clima = obtener_bloque_clima_para_nat(
                pregunta=pregunta,
                ctx_agro=ctx_agro,
            )
            if bloque_clima:
                bloque_ctx_prompt += f"{bloque_clima}\n\n"
        except _ERRORES_HOOK_NAT:
            logger.exception('Nat Open-Meteo: error al obtener clima')
        bloque_modo = armar_instruccion_modo(routing.modo, routing.escala_premium)
        bloque_consulta = (
            f"CONSULTA DEL PRODUCTOR:\n{pregunta}\n\n"
            f"{bloque_ctx_prompt}"
            f"{bloque_modo}"
            f"DIAGNÓSTICO VISIÓN (si aplica):\n{diagnostico_vision or 'N/A'}\n\n"
            f"INFORMACIÓN OFICIAL DE EKI (fuente principal — use esto con precisión):\n{contexto_rag or '[VACIO]'}\n\n"
            f"INFORMACIÓN COMPLEMENTARIA WEB (solo si la oficial no alcanza):\n{contexto_web or '[VACIO]'}\n\n"
            "Recuerde: nunca mencione al productor términos como RAG, base de "
            "conocimiento, fragmento o documento indexado. Hable como agrónoma formal de eki (siempre de usted).\n"
            "Si la consulta parece error de tipeo, ofrezca 1–2 interpretaciones plausibles "
            "con '¿Quiso decir...?' antes de conclusiones fuertes.\n"
            "Si INFORMACIÓN OFICIAL incluye listas Excel (producto, precio, dosis), "
            "use solo esas cifras; si no aparecen, no las invente.\n"
            "FORMATO WHATSAPP: máximo 2–3 párrafos cortos; una idea por mensaje; "
            "sin ensayos ni listas largas. Si hay FUENTE INSTITUCIONAL AGROSAVIA, "
            "atribuya en una frase (según AGROSAVIA / título); no pegue el abstract."
        )
        if sesion_comercial is not None:
            # Memoria en SesionComercial; no duplicar WhatsappLog en el prompt.
            messages = armar_messages_para_openai(
                sesion=sesion_comercial,
                nuevo_mensaje=bloque_consulta,
                cliente=cliente,
            )
        else:
            user_prompt = bloque_consulta
            if historial_chat:
                user_prompt = (
                    f"{bloque_consulta}\n\n"
                    f"HISTORIAL RECIENTE (referencia):\n{historial_chat}"
                )
            messages = [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt},
            ]
        modelo = routing.modelo
        temperatura = 0.1 if routing.escala_premium else 0.15
        try:
            max_out = int(getattr(settings, 'BOT_COMERCIAL_OPENAI_MAX_TOKENS', 420) or 420)
        except (TypeError, ValueError):
            max_out = 420
        max_out = max(280, min(max_out, 700))
        try:
            from core.canal.sandbox_canal import sandbox_meta_activo
            from core.agentes.sandbox_agentes import max_tokens_linea_meta

            if sandbox_meta_activo():
                max_out = min(max_out, max_tokens_linea_meta())
        except _ERRORES_HOOK_NAT:
            logger.exception('nat_sandbox_max_tokens_fail')
        from core.agentes.presupuesto_llm import debe_degradar

        cliente_id = getattr(cliente, 'pk', None)
        if debe_degradar(cliente_id):
            texto = _bot_comercial_respuesta_sin_llm(
                pregunta, contexto_rag, contexto_web=contexto_web, cliente=cliente,
            )
        else:
            modelo, texto = _completar_nat(client, modelo, messages, max_out, temperatura, cliente_id)
        if not texto:
            texto = _bot_comercial_respuesta_sin_llm(
                pregunta, contexto_rag, contexto_web=contexto_web, cliente=cliente,
            )
        latencia_ms = int((time.time() - inicio) * 1000)
        usage = None
        try:
            from core.agentes.eventos_ia import emit_ia_agent_triggered

            meta_evt = {
                'tiene_rag': bool(contexto_rag),
                'tiene_web': bool(contexto_web),
                'routing_modo': routing.modo,
                'routing_razon': routing.razon,
                'escala_premium': routing.escala_premium,
                'rag_max_similitud': routing.rag_max_similitud,
            }
            if isinstance(agrosavia_meta, dict):
                meta_evt.update({
                    k: agrosavia_meta.get(k)
                    for k in (
                        'agrosavia_usada',
                        'agrosavia_items',
                        'agrosavia_chars',
                        'agrosavia_consultada',
                    )
                    if k in agrosavia_meta
                })
            emit_ia_agent_triggered(
                cliente=cliente,
                agente='nati',
                mensaje=pregunta,
                respuesta=texto,
                modelo=modelo,
                latencia_ms=latencia_ms,
                tokens_in=getattr(usage, 'prompt_tokens', None) if usage else None,
                tokens_out=getattr(usage, 'completion_tokens', None) if usage else None,
                canal='whatsapp_comercial',
                metadata=meta_evt,
            )
        except _ERRORES_HOOK_NAT:
            logger.exception('nat_emit_ia_triggered_fail')
        return texto
    except (ImportError, OSError, RuntimeError, TypeError, ValueError) as e:
        logger.exception("Bot Comercial LLM fallback: %s", e)
        if contexto_rag:
            return (
                "Le comparto lo que encontré en la información oficial de eki:\n\n"
                f"{contexto_rag[:1000]}\n\n"
                "Para cotizar, indíqueme cantidad y municipio."
            )
        if contexto_web:
            return (
                "Aún no tengo suficiente contenido indexado para responder con exactitud. "
                "Encontré estas referencias externas de apoyo:\n\n"
                f"{contexto_web[:1000]}\n\n"
                "Si sube fichas técnicas o precios al equipo eki, podré darle una recomendación directa."
            )
        return _bot_comercial_sin_contexto_natural(pregunta, cliente=cliente)


def _bot_comercial_historial_reciente(telefono: str, max_turnos: int = 6, max_chars: int = 1200) -> str:
    """Construye memoria de conversación comercial desde WhatsappLog."""
    if not telefono:
        return ''

    try:
        max_turnos = int(max_turnos or 6)
    except (TypeError, ValueError):
        max_turnos = 6
    # Sandbox / memoria larga: hasta 28 pares; prod típico sigue en 12 vía settings.
    max_turnos = max(2, min(max_turnos, 28))

    try:
        max_chars = int(max_chars or 1200)
    except (TypeError, ValueError):
        max_chars = 1200
    max_chars = max(300, min(max_chars, 8000))

    logs_qs = WhatsappLog.objects.filter(
            telefono=telefono,
            agente_usado='BOT_COMERCIAL',
        ).exclude(mensaje__isnull=True).exclude(mensaje='')

    # Sandbox: corte de memoria solo con *reiniciar* (no al entrar a Agrónomo)
    try:
        from core.sandbox_menu import memoria_corte_nat

        corte = memoria_corte_nat(telefono)
        if corte is not None:
            logs_qs = logs_qs.filter(fecha__gte=corte)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_memoria_corte_fail')

    logs = list(logs_qs.order_by('-fecha')[: (max_turnos * 3)])

    if not logs:
        return ''

    import re

    lineas = []
    for log in reversed(logs):
        texto = re.sub(r'\s+', ' ', str(log.mensaje or '').strip())
        if not texto:
            continue
        if texto.startswith('[MEDIA:'):
            continue

        if len(texto) > 260:
            texto = f"{texto[:257]}..."

        tipo = str(log.tipo or '').upper()
        rol = 'Cliente' if tipo == 'INCOMING' else 'Bot'
        lineas.append(f"{rol}: {texto}")

    if not lineas:
        return ''

    # Recorta por caracteres conservando las líneas más recientes.
    salida = []
    total = 0
    for linea in reversed(lineas):
        costo = len(linea) + 1
        if total + costo > max_chars:
            break
        salida.append(linea)
        total += costo

    salida.reverse()
    return '\n'.join(salida)


def _obtener_o_crear_sesion_comercial(telefono: str, cliente=None, horas_expira: int = 4):
    from django.utils import timezone as _tz
    from core.models import SesionComercial

    telefono = (telefono or '').strip()
    if not telefono:
        return None
    ahora = _tz.now()
    delta = timedelta(hours=max(1, int(horas_expira or 4)))
    sesion = (
        SesionComercial.objects.filter(telefono=telefono)
        .order_by('-fecha_ultimo_mensaje')
        .first()
    )
    if not sesion:
        return SesionComercial.objects.create(telefono=telefono, cliente=cliente)

    if sesion.fecha_ultimo_mensaje and sesion.fecha_ultimo_mensaje < (ahora - delta):
        sesion.historial_mensajes = []
        sesion.cliente = cliente
        sesion.save(update_fields=['historial_mensajes', 'cliente', 'fecha_ultimo_mensaje'])
    elif cliente and sesion.cliente_id != getattr(cliente, 'id', None):
        sesion.cliente = cliente
        sesion.save(update_fields=['cliente', 'fecha_ultimo_mensaje'])
    return sesion


def _actualizar_sesion_comercial(sesion, mensaje_usuario: str, respuesta_bot: str):
    if sesion is None:
        return
    historial = list(sesion.historial_mensajes or [])
    historial.append({'role': 'user', 'content': (mensaje_usuario or '')[:3000]})
    historial.append({'role': 'assistant', 'content': (respuesta_bot or '')[:3000]})
    if len(historial) > 20:
        historial = historial[-20:]
    sesion.historial_mensajes = historial
    sesion.save(update_fields=['historial_mensajes', 'fecha_ultimo_mensaje'])


def _bot_comercial_diagnosticar_imagen(media_url: str, media_type: str, cliente=None) -> str:
    """Diagnóstico preliminar de imagen de cultivo (hipótesis, sin veredicto cerrado)."""
    from core.bot_comercial.vision import diagnosticar_imagen_cultivo

    return diagnosticar_imagen_cultivo(media_url, media_type, cliente=cliente)


def _procesar_bot_comercial_twilio_webhook(post_data, forzar_canal=False):
    """Webhook dedicado para bot comercial (texto libre, voz e imagen)."""
    from contextlib import nullcontext

    from core.agentes.sandbox_agentes import identidad_agronomo_eki
    from core.canal.sandbox_canal import activar_sandbox_meta_si_inbound

    identidad = identidad_agronomo_eki() if forzar_canal else nullcontext()
    token = _NAT_RESPUESTA.set('')
    token_cierre = _NAT_SIN_PREGUNTA.set(bool(forzar_canal) and _toca_ficha_nat(post_data))
    try:
        with activar_sandbox_meta_si_inbound(post_data), identidad:
            resultado = _procesar_bot_comercial_twilio_webhook_cuerpo(post_data, forzar_canal=forzar_canal)
            if forzar_canal:
                _despues_de_nat(post_data, _NAT_RESPUESTA.get())
            return resultado
    finally:
        _NAT_SIN_PREGUNTA.reset(token_cierre)
        _NAT_RESPUESTA.reset(token)


def _telefono_linea_principal(post_data) -> str:
    """El teléfono si el turno viene de la línea principal con la ficha prendida; si no, vacío."""
    if post_data.get('_eki_linea_principal') != '1' or not getattr(settings, 'EKI_ASESORIA_CONTEXTO', False):
        return ''
    from core.agentes.nati import normalizar_telefono_whatsapp

    return normalizar_telefono_whatsapp(str(post_data.get('From') or '')) or ''


def _toca_ficha_nat(post_data) -> bool:
    telefono = _telefono_linea_principal(post_data)
    if not telefono or post_data.get('_eki_derivado') == '1':
        return False
    from core.lineas.principal.asesores import toca_ficha

    return toca_ficha(telefono)


def _despues_de_nat(post_data, respuesta: str) -> None:
    """Línea principal: tras responder Nat, el cierre si se derivó o una pregunta de la ficha.

    Nat ya respondió: un fallo aquí no puede subir, o el webhook avisa error o Celery repite la respuesta.
    """
    telefono = _telefono_linea_principal(post_data) if respuesta else ''
    if not telefono:
        return
    from core.lineas.principal.asesores import despues_de_nat

    try:
        despues_de_nat(
            telefono,
            str(post_data.get('To') or ''),
            respuesta,
            derivado=post_data.get('_eki_derivado') == '1',
            secundario=str(post_data.get('_eki_secundario') or ''),
        )
    except (DatabaseError, OSError, RuntimeError, TypeError, ValueError):
        logger.exception('nat_despues_fail')


def _procesar_bot_comercial_twilio_webhook_cuerpo(post_data, forzar_canal=False):
    """Webhook Twilio dedicado para bot comercial (texto libre, voz e imagen)."""
    from core.bot_comercial.consulta import armar_respuesta_nat
    from core.bot_comercial.entrada import preparar_entrada
    from core.bot_comercial.salida import entregar_respuesta_nat

    entrada = preparar_entrada(post_data, forzar_canal=forzar_canal)
    if entrada is None:
        return
    armado = armar_respuesta_nat(entrada)
    entregar_respuesta_nat(
        entrada=entrada,
        texto_respuesta=armado['texto_respuesta'],
        llevar_entendio=armado['llevar_entendio'],
        consulta=armado['consulta'],
        routing=armado['routing'],
        rag_chunks=armado['rag_chunks'],
    )

