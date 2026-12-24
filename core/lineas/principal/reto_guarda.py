"""Guarda del reto final y de la nota de cierre.

Mientras el estudiante responde el reto o la nota 1-10, el mensaje tiene que
seguir el flujo del curso. El router de asesoría depende de la sesión del canal,
no del estado de la línea: si la sesión quedó en menú, el «9» de la nota iba al
menú de Formación/Asesoría y el certificado no salía.
"""

from __future__ import annotations

from django.conf import settings

from core.conversacion.estado_linea import EstadoLinea
from core.models import Estudiante

ESTADO_RETO = 'esperando_respuesta_reto'
ESTADO_NOTA = 'esperando_nota_cierre'


def _phone_id_turno() -> str:
    from core.canal.sandbox_canal import phone_id_de_salida

    actual = (phone_id_de_salida() or '').strip()
    if actual:
        return actual
    return str(getattr(settings, 'SANDBOX_WHATSAPP_PHONE_ID', '') or '').strip()


def _estado_onboarding_turno(telefono: str) -> str:
    tel = (telefono or '').strip().lstrip('+')
    if not tel:
        return ''
    est = Estudiante.objects.filter(telefono__in=[tel, f'+{tel}']).first()
    if est is None:
        return ''
    phone_id = _phone_id_turno()
    if phone_id:
        fila = EstadoLinea.objects.filter(estudiante_id=est.id, phone_id=phone_id).first()
        if fila is not None:
            return fila.estado_onboarding or ''
    return est.estado_onboarding or ''


def esta_en_reto_final(telefono: str) -> bool:
    return _estado_onboarding_turno(telefono) == ESTADO_RETO


def esta_en_nota_cierre(telefono: str) -> bool:
    return _estado_onboarding_turno(telefono) == ESTADO_NOTA


def curso_debe_atender(telefono: str) -> bool:
    """True si el turno es del curso: reto o nota 1-10, no menú ni asesoría."""
    estado = _estado_onboarding_turno(telefono)
    return estado in (ESTADO_RETO, ESTADO_NOTA)
