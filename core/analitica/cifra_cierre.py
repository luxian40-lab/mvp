"""Cifra de cierre para Sistema. Conteos, sin listar estudiantes."""
from __future__ import annotations

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

_LLEGARON = ('DELIVERED', 'READ', 'RECEIVED')
_NO_LLEGARON = ('UNDELIVERED', 'FAILED')
_MARCA_ARCHIVO = '[' + 'MEDIA:'


def _estados(nombres: tuple[str, ...]) -> Q:
    consulta = Q()
    for nombre in nombres:
        consulta |= Q(estado__iexact=nombre)
    return consulta


def cifra_cierre_curso(*, dias: int = 7) -> dict:
    """
    Tres conteos del cierre de 2026.

    Un curso marcado completo es la bandera del progreso, no el diploma.
    Un archivo llegó solo si el estado de WhatsApp es entregado, leído o recibido.
    Lo enviado sin ese estado queda sin confirmación.
    """
    from core.models import Certificado, ProgresoEstudiante, WhatsappLog

    ventana = max(1, min(int(dias or 7), 30))
    desde = timezone.now() - timedelta(days=ventana)
    media = WhatsappLog.objects.filter(
        tipo='SENT',
        fecha__gte=desde,
        mensaje__contains=_MARCA_ARCHIVO,
    )
    llegaron = media.filter(_estados(_LLEGARON)).count()
    no_llegaron = media.filter(_estados(_NO_LLEGARON)).count()
    archivos = media.count()
    return {
        'dias': ventana,
        'cursos_completos': ProgresoEstudiante.objects.filter(completado=True).count(),
        'diplomas_emitidos': Certificado.objects.filter(emitido=True).count(),
        'archivos': archivos,
        'archivos_llegaron': llegaron,
        'archivos_no_llegaron': no_llegaron,
        'archivos_sin_confirmacion': archivos - llegaron - no_llegaron,
    }
