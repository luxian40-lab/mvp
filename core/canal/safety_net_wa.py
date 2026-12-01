"""Safety net del turno WhatsApp (Corte T2/T6).

Si el cuerpo del webhook explota, el alumno no debe quedar mudo.
- Turno Meta: sale por Graph (Sender de la línea), nunca instancia Twilio.
- Turno Twilio (demo/aula): sigue por Client de Twilio.
- Siempre: log estructurado `safety_net_wa` con phone_id y suelta el lock
  `_leccion_enviando` del turno retenido.
"""
from __future__ import annotations

import logging

from django.conf import settings

logger = logging.getLogger(__name__)

TEXTO_PROBLEMA_TECNICO = (
    '⚠️ Tuvimos un problema técnico momentáneo. '
    'Por favor vuelve a escribir tu mensaje para continuar.'
)
AGENTE_SAFETY_NET = 'safety_net_wa'


def _telefono_de(post_data) -> str:
    bruto = str((post_data or {}).get('From') or '').strip()
    if bruto.startswith('whatsapp:'):
        return bruto[len('whatsapp:'):]
    return bruto


def _phone_id_de(post_data) -> str:
    return str((post_data or {}).get('_eki_phone_number_id') or '').strip()


def _es_meta(post_data) -> bool:
    from core.canal.sandbox_canal import inbound_es_meta

    return inbound_es_meta(post_data)


def _soltar_lock_leccion() -> None:
    from core.conversacion.response_templates import soltar_turno_entrega_actual

    soltar_turno_entrega_actual()


def _enviar_por_meta(telefono: str, phone_id: str) -> dict:
    from core.lineas.sender import sender_de_linea

    return sender_de_linea(phone_id).texto(
        telefono,
        TEXTO_PROBLEMA_TECNICO,
        agente=AGENTE_SAFETY_NET,
    )


def _enviar_por_twilio(telefono: str) -> None:
    from twilio.rest import Client

    account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
    auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
    twilio_number = str(
        getattr(settings, 'TWILIO_PHONE_NUMBER', 'whatsapp:+573202948806') or ''
    ).strip()
    if not account_sid or not auth_token:
        raise RuntimeError('twilio_creds_faltan')
    destino = telefono if telefono.startswith('whatsapp:') else f'whatsapp:{telefono}'
    Client(account_sid, auth_token).messages.create(
        body=TEXTO_PROBLEMA_TECNICO,
        from_=twilio_number,
        to=str(destino).strip(),
    )


def enviar_safety_net(post_data, exc: BaseException | None = None) -> bool:
    """Avisa al alumno y suelta el lock. Devuelve True si el aviso salió."""
    telefono = _telefono_de(post_data)
    phone_id = _phone_id_de(post_data)
    canal = 'meta' if _es_meta(post_data) else 'twilio'
    causa = type(exc).__name__ if exc is not None else 'desconocida'
    sid = str((post_data or {}).get('MessageSid') or '')[:64]

    logger.error(
        'safety_net_wa canal=%s phone_id=%s sid=%s causa=%s',
        canal,
        phone_id or '-',
        sid or '-',
        causa,
    )
    if not telefono:
        _soltar_lock_leccion()
        return False

    enviado = False
    try:
        if canal == 'meta':
            if not phone_id:
                raise RuntimeError('meta_sin_phone_id')
            _enviar_por_meta(telefono, phone_id)
        else:
            _enviar_por_twilio(telefono)
        enviado = True
    except Exception:
        logger.exception(
            'safety_net_wa_fallo canal=%s phone_id=%s',
            canal,
            phone_id or '-',
        )
    finally:
        _soltar_lock_leccion()
    return enviado
