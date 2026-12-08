"""Subida y reutilización de media_id en Graph (P4-full)."""
from __future__ import annotations

import hashlib
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def media_id_habilitado() -> bool:
    return bool(getattr(settings, 'EKI_MEDIA_ID_ENABLED', False))


def _phone_id(phone_id: str | None) -> str:
    if phone_id:
        return str(phone_id).strip()
    from core.canal.sandbox_canal import phone_id_de_salida

    return (phone_id_de_salida() or '').strip()


def _tipo_desde_url(url: str) -> str:
    u = (url or '').lower().split('?')[0]
    if any(u.endswith(ext) for ext in ('.mp4', '.mov', '.3gp', '.webm')):
        return 'video/mp4'
    if any(u.endswith(ext) for ext in ('.mp3', '.ogg', '.opus', '.amr', '.m4a', '.wav', '.aac')):
        return 'audio/ogg'
    if u.endswith('.pdf'):
        return 'application/pdf'
    return 'image/jpeg'


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data or b'').hexdigest()


def subir_a_graph(phone_id: str, data: bytes, mime: str) -> str | None:
    from core.canal.meta_waba import _headers, _version

    headers = _headers()
    pnid = _phone_id(phone_id)
    if not headers or not pnid or not data:
        return None
    base = str(getattr(settings, 'WHATSAPP_GRAPH_BASE_URL', 'https://graph.facebook.com')).rstrip('/')
    # media_id de upload caduca ~30 días (verificado 2026-10-03 en doc Media Cloud API).
    url = f'{base}/{_version()}/{pnid}/media'
    try:
        resp = requests.post(
            url,
            headers={k: v for k, v in headers.items() if k.lower() != 'content-type'},
            files={
                'file': ('media.bin', data, mime),
                'messaging_product': (None, 'whatsapp'),
                'type': (None, mime),
            },
            timeout=60,
        )
        resp.raise_for_status()
        payload = resp.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning('media_wa_subida_fail phone_id=%s err=%s', pnid, exc)
        return None
    mid = str((payload or {}).get('id') or '').strip()
    return mid or None


def resolver_media_id(url_origen: str, phone_id: str | None = None) -> str | None:
    """
    Devuelve media_id de Graph si EKI_MEDIA_ID_ENABLED; si no, None (el caller usa link).
    Reutiliza por sha256 del contenido y phone id.
    """
    if not media_id_habilitado():
        return None
    url = (url_origen or '').strip()
    pnid = _phone_id(phone_id)
    if not url.startswith('https://') or not pnid:
        return None

    from core.canal.models_p4_wa import MediaWA

    try:
        descarga = requests.get(url, timeout=30)
        descarga.raise_for_status()
    except requests.RequestException as exc:
        logger.warning('media_wa_descarga_fail url=%s err=%s', url[:80], exc)
        return None
    data = descarga.content or b''
    if not data:
        return None
    digest = sha256_bytes(data)
    existente = MediaWA.objects.filter(sha256=digest, phone_id=pnid).first()
    if existente and existente.media_id:
        return existente.media_id
    mime = (descarga.headers.get('Content-Type') or _tipo_desde_url(url)).split(';')[0].strip()
    mid = subir_a_graph(pnid, data, mime or _tipo_desde_url(url))
    if not mid:
        return None
    MediaWA.objects.update_or_create(
        sha256=digest,
        phone_id=pnid,
        defaults={'url_origen': url[:2000], 'media_id': mid},
    )
    return mid