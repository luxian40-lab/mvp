"""Lectura horaria de quality_rating y messaging_limit_tier por Graph."""
from __future__ import annotations

import logging

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# Verificado 2026-12-07 contra Phone Numbers — Cloud API (Meta for Developers).
_CAMPOS_GRAPH = 'quality_rating,messaging_limit_tier'


def numero_wa_estado_habilitado() -> bool:
    return bool(getattr(settings, 'EKI_NUMERO_WA_ESTADO_ENABLED', False))


def phone_ids_a_sincronizar() -> list[str]:
    ids: list[str] = []
    try:
        from core.lineas.modelo import LineaWhatsapp

        ids.extend(
            LineaWhatsapp.objects.filter(activo=True)
            .values_list('phone_id', flat=True)
        )
    except Exception:
        logger.debug('numero_wa_sin_lineas_bd', exc_info=True)
    default = (getattr(settings, 'WHATSAPP_PHONE_ID', None) or '').strip()
    vistos = set()
    salida = []
    for raw in [*ids, default]:
        pnid = str(raw or '').strip()
        if not pnid or pnid in vistos:
            continue
        vistos.add(pnid)
        salida.append(pnid)
    return salida


def _graph_url(phone_id: str) -> tuple[str, dict[str, str]] | None:
    from core.canal.meta_waba import _headers, _version

    headers = _headers()
    if not headers:
        return None
    base = str(getattr(settings, 'WHATSAPP_GRAPH_BASE_URL', 'https://graph.facebook.com')).rstrip('/')
    version = _version()
    url = f'{base}/{version}/{phone_id}'
    return url, headers


def leer_estado_graph(phone_id: str) -> dict | None:
    par = _graph_url(phone_id)
    if not par:
        return None
    url, headers = par
    try:
        resp = requests.get(
            url,
            params={'fields': _CAMPOS_GRAPH},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning('numero_wa_graph_fail phone_id=%s err=%s', phone_id, exc)
        return None
    if not isinstance(data, dict) or data.get('error'):
        logger.warning('numero_wa_graph_error phone_id=%s payload=%s', phone_id, data)
        return None
    return {
        'calidad': str(data.get('quality_rating') or '').strip().upper(),
        'tier': str(data.get('messaging_limit_tier') or '').strip(),
    }


def guardar_estado(phone_id: str, calidad: str, tier: str):
    from core.canal.models_p4_wa import NumeroWAEstado

    ahora = timezone.now()
    anterior = (
        NumeroWAEstado.objects.filter(phone_id=phone_id)
        .values_list('calidad', flat=True)
        .first()
    )
    NumeroWAEstado.objects.update_or_create(
        phone_id=phone_id,
        defaults={
            'calidad': (calidad or '')[:16],
            'tier': (tier or '')[:64],
            'leido_en': ahora,
        },
    )
    calidad_n = (calidad or '').strip().upper()
    if calidad_n == 'YELLOW' and anterior != 'YELLOW':
        logger.warning('numero_wa_calidad_amarilla phone_id=%s', phone_id)
    if calidad_n == 'RED' and anterior != 'RED':
        logger.error('numero_wa_calidad_roja phone_id=%s', phone_id)
        if getattr(settings, 'EKI_PAUSA_CAMPANA_CALIDAD_ROJA', False):
            from core.campanas.campana_meta_ritmo import pausar_campanas_por_linea

            pausar_campanas_por_linea(phone_id, 'calidad_numero_roja')


def sincronizar_todos() -> dict:
    if not numero_wa_estado_habilitado():
        return {'habilitado': False, 'leidos': 0}
    leidos = 0
    for phone_id in phone_ids_a_sincronizar():
        payload = leer_estado_graph(phone_id)
        if not payload:
            continue
        guardar_estado(phone_id, payload['calidad'], payload['tier'])
        leidos += 1
    return {'habilitado': True, 'leidos': leidos}