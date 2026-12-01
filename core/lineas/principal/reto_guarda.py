"""Guarda del reto final en la línea principal.

Mientras el estudiante responde el reto, el mensaje tiene que seguir el flujo del
curso. El router de asesoría depende de la sesión del canal, no del estado del
estudiante: si la sesión quedó en asesoría, cualquier texto (incluido
«entrega del certificado») iba al asesor de finanzas y el reto no avanzaba.
"""

from __future__ import annotations

from django.conf import settings

from core.conversacion.estado_linea import EstadoLinea
from core.models import Estudiante

ESTADO_RETO = 'esperando_respuesta_reto'


def esta_en_reto_final(telefono: str) -> bool:
    tel = (telefono or '').strip().lstrip('+')
    if not tel:
        return False
    est = Estudiante.objects.filter(telefono__in=[tel, f'+{tel}']).first()
    if est is None:
        return False
    phone_id = str(getattr(settings, 'SANDBOX_WHATSAPP_PHONE_ID', '') or '').strip()
    if phone_id:
        fila = EstadoLinea.objects.filter(estudiante_id=est.id, phone_id=phone_id).first()
        if fila is not None:
            return fila.estado_onboarding == ESTADO_RETO
    return est.estado_onboarding == ESTADO_RETO
