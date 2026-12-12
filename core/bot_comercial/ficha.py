"""Ficha de negocio en línea principal tras Nat (línea principal)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import DatabaseError

logger = logging.getLogger(__name__)


def _perfil_para_nat(telefono: str) -> str:
    from core.lineas.principal.contexto_asesoria import bloque_perfil

    perfil = bloque_perfil(telefono)
    from core.bot_comercial.webhook import _NAT_SIN_PREGUNTA

    if not _NAT_SIN_PREGUNTA.get():
        return perfil
    from core.lineas.principal.ficha_negocio import SIN_PREGUNTA_FINAL

    return '\n\n'.join(x for x in (perfil, SIN_PREGUNTA_FINAL) if x)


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