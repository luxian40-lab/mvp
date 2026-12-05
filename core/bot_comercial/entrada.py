"""Entrada del webhook Nat: status, dedupe, audio, sesión y contexto agro.

Movido desde ``_procesar_bot_comercial_twilio_webhook_cuerpo`` sin cambiar
comportamiento. Devuelve ``None`` si el turno ya se atendió o se ignora;
si no, un dict con lo que el orquestador necesita para responder.
"""
from __future__ import annotations

import logging
import re

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone

from core.models import Cliente, WhatsappLog

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)

logger = logging.getLogger(__name__)


def _cortar_status_callback(post_data) -> bool:
    """True si era status Twilio y ya se registró."""
    from core.bot_comercial.webhook import _registrar_estado_twilio_callback

    status = post_data.get('MessageStatus', post_data.get('SmsStatus', ''))
    if status and status.lower() in [
        'queued', 'sending', 'sent', 'delivered', 'undelivered', 'failed', 'read',
    ]:
        _registrar_estado_twilio_callback(post_data)
        return True
    return False


def _es_duplicado_incoming(msg_sid: str) -> bool:
    if not msg_sid:
        return False
    if WhatsappLog.objects.filter(
        mensaje_id=msg_sid,
        tipo='INCOMING',
        agente_usado='BOT_COMERCIAL',
    ).exists():
        logger.info("♻️ Bot comercial: webhook duplicado ignorado | sid=%s", msg_sid)
        return True
    return False


def _normalizar_telefonos(msg_from: str, msg_to: str) -> tuple[str, str]:
    if msg_from.startswith('whatsapp:'):
        msg_from = msg_from.replace('whatsapp:', '')
    if msg_to.startswith('whatsapp:'):
        msg_to = msg_to.replace('whatsapp:', '')
    telefono_limpio = re.sub(r'\D', '', msg_from)
    to_limpio = re.sub(r'\D', '', msg_to)
    if len(telefono_limpio) == 10:
        telefono_limpio = f"57{telefono_limpio}"
    return telefono_limpio, to_limpio


def _aplicar_audio_si_hay(msg_body: str, num_media: int, media_type: str, media_url: str) -> str:
    from core.bot_comercial.webhook import _transcribir_audio_twilio

    if num_media > 0 and ('audio' in media_type or 'ogg' in media_type):
        transcripcion = _transcribir_audio_twilio(media_url, media_type=media_type)
        if transcripcion:
            return transcripcion
        if not msg_body:
            return '[AUDIO_NO_TRANSCRITO]'
    return msg_body


def _registrar_incoming(
    *, telefono_limpio: str, msg_body: str, msg_sid: str, media_type: str,
) -> None:
    WhatsappLog.objects.create(
        telefono=telefono_limpio,
        mensaje=msg_body or f'[MEDIA:{media_type}]',
        mensaje_id=msg_sid,
        tipo='INCOMING',
        es_audio=('audio' in media_type),
        agente_usado='BOT_COMERCIAL',
    )
    try:
        from core.agentes.eventos_ia import emit_webhook_recibido
        from core.agentes.ai_capabilities import resolver_ai_capability

        if resolver_ai_capability('eventos_ia'):
            emit_webhook_recibido(
                mensaje=msg_body or f'[MEDIA:{media_type}]',
                telefono=telefono_limpio,
                canal='whatsapp_comercial',
            )
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_emit_webhook_recibido_fail')


def _memoria_y_saludo(telefono_limpio: str, msg_body: str, msg_normalizado: str):
    from core.bot_comercial.webhook import _bot_comercial_historial_reciente

    memoria_turnos = int(getattr(settings, 'BOT_COMERCIAL_MEMORY_TURNOS', 12) or 12)
    memoria_chars = int(getattr(settings, 'BOT_COMERCIAL_MEMORY_MAX_CHARS', 3600) or 3600)
    try:
        from core.models import SandboxCanalSesion

        if SandboxCanalSesion.objects.filter(telefono=telefono_limpio, modo='nat').exists():
            memoria_turnos = max(memoria_turnos, 28)
            memoria_chars = max(memoria_chars, 6000)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_memoria_sandbox_fail')

    historial_chat = _bot_comercial_historial_reciente(
        telefono=telefono_limpio,
        max_turnos=memoria_turnos,
        max_chars=memoria_chars,
    )
    if historial_chat:
        logger.info(
            "🧠 Memoria chat comercial aplicada | telefono=%s | chars=%s",
            telefono_limpio,
            len(historial_chat),
        )

    es_saludo = False
    try:
        from core.agentes.nat_diagnostico import mensaje_es_solo_saludo

        es_saludo = mensaje_es_solo_saludo(msg_body)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_mensaje_es_solo_saludo_fail')
        es_saludo = bool(
            re.match(
                r'^(hola|buenas|buenos dias|buen día|buenas tardes|buenas noches|hey|que tal|qué tal)\b',
                msg_normalizado,
            )
        )
    return historial_chat, es_saludo


def _cliente_y_sesion(msg_to: str, telefono_limpio: str):
    from core.bot_comercial.webhook import _obtener_o_crear_sesion_comercial
    from core.agentes.nati import resolver_cliente_desde_numero_whatsapp

    cliente_id_cfg = int(getattr(settings, 'BOT_COMERCIAL_CLIENTE_ID', 0) or 0)
    cliente_nati = resolver_cliente_desde_numero_whatsapp(msg_to)
    if not cliente_nati and cliente_id_cfg:
        try:
            cliente_nati = Cliente.objects.filter(id=cliente_id_cfg, activo=True).first()
        except (DatabaseError, TypeError, ValueError) as e:
            logger.exception(
                "Bot comercial: no se pudo cargar Cliente id=%s para Nat: %s",
                cliente_id_cfg, e,
            )
    sesion_comercial = _obtener_o_crear_sesion_comercial(
        telefono=telefono_limpio,
        cliente=cliente_nati,
        horas_expira=int(getattr(settings, 'BOT_COMERCIAL_SESSION_HOURS', 4) or 4),
    )
    return cliente_nati, sesion_comercial


def _contexto_agro_entrada(telefono_limpio: str, sesion_comercial, cliente_nati, msg_body: str):
    from core.bot_comercial.webhook import _perfil_para_nat

    ctx_agro = None
    bloque_contexto_agro = _perfil_para_nat(telefono_limpio)
    try:
        from core.agentes.ai_capabilities import resolver_ai_capability
        from core.agentes.contexto_agro import (
            actualizar_contexto_desde_mensaje,
            formatear_bloque_contexto_para_prompt,
        )

        if resolver_ai_capability('nati_structured_context', cliente=cliente_nati):
            ctx_agro = actualizar_contexto_desde_mensaje(sesion_comercial, msg_body)
            bloque_contexto_agro = '\n\n'.join(
                x for x in (
                    bloque_contexto_agro,
                    formatear_bloque_contexto_para_prompt(ctx_agro),
                ) if x
            )
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_contexto_agro_fail')
    return ctx_agro, bloque_contexto_agro


def preparar_entrada(post_data, forzar_canal=False) -> dict | None:
    """None = salir del webhook. dict = continuar con respuesta."""
    from core.agentes.bot_comercial_routing import es_numero_comercial_conocido
    from core.agentes.eventos_ia import set_trace_id

    if _cortar_status_callback(post_data):
        return None

    msg_body = (post_data.get('Body', '') or '').strip()
    msg_from = post_data.get('From', '')
    msg_to = post_data.get('To', '')
    from_number_respuesta = msg_to
    msg_sid = post_data.get('MessageSid', f'botcom_{timezone.now().timestamp()}')
    num_media = int(post_data.get('NumMedia', 0) or 0)
    media_type = post_data.get('MediaContentType0', '') or ''
    media_url = post_data.get('MediaUrl0', '') or ''

    if _es_duplicado_incoming(msg_sid):
        return None

    set_trace_id()
    telefono_limpio, to_limpio = _normalizar_telefonos(msg_from, msg_to)

    if (not forzar_canal) and to_limpio and not es_numero_comercial_conocido(to_limpio):
        logger.info(
            "Webhook bot comercial ignorado: To=%s no es línea Nat (global/org/sandbox)",
            to_limpio,
        )
        return None

    msg_body = _aplicar_audio_si_hay(msg_body, num_media, media_type, media_url)
    if not msg_body and num_media == 0:
        logger.info("ℹ️ Bot comercial: webhook sin contenido ignorado | sid=%s", msg_sid)
        return None

    _registrar_incoming(
        telefono_limpio=telefono_limpio,
        msg_body=msg_body,
        msg_sid=msg_sid,
        media_type=media_type,
    )

    msg_normalizado = re.sub(r'\s+', ' ', (msg_body or '').strip().lower())
    historial_chat, es_saludo = _memoria_y_saludo(telefono_limpio, msg_body, msg_normalizado)
    canal_rag = str(getattr(settings, 'BOT_COMERCIAL_RAG_CANAL', 'bot_comercial') or 'bot_comercial')
    cliente_nati, sesion_comercial = _cliente_y_sesion(msg_to, telefono_limpio)
    ctx_agro, bloque_contexto_agro = _contexto_agro_entrada(
        telefono_limpio, sesion_comercial, cliente_nati, msg_body,
    )

    return {
        'msg_body': msg_body,
        'msg_sid': msg_sid,
        'from_number_respuesta': from_number_respuesta,
        'num_media': num_media,
        'media_type': media_type,
        'media_url': media_url,
        'telefono_limpio': telefono_limpio,
        'msg_normalizado': msg_normalizado,
        'historial_chat': historial_chat,
        'es_saludo': es_saludo,
        'cliente_nati': cliente_nati,
        'sesion_comercial': sesion_comercial,
        'canal_rag': canal_rag,
        'bloque_contexto_agro': bloque_contexto_agro,
        'ctx_agro': ctx_agro,
    }
