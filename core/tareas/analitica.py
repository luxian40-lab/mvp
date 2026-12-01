"""Tareas Celery de analítica P7 (resumen diario)."""
from __future__ import annotations

import logging
from datetime import date

from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)


@shared_task(name='core.tasks.resumen_diario_padre')
def resumen_diario_padre():
    """
    Encola un job por cliente para el último día cerrado.
    Con EKI_RESUMEN_DIARIO_ENABLED=false no hace nada.
    """
    if not getattr(settings, 'EKI_RESUMEN_DIARIO_ENABLED', False):
        return {'omitido': True, 'motivo': 'EKI_RESUMEN_DIARIO_ENABLED'}
    from core.analitica.resumen_diario_service import fecha_resumen_ultimo_dia_cerrado
    from core.models import Cliente

    fecha = fecha_resumen_ultimo_dia_cerrado()
    encolados = 0
    for cliente_id in Cliente.objects.values_list('id', flat=True).iterator():
        resumen_diario_cliente.delay(cliente_id, fecha.isoformat())
        encolados += 1
    logger.info('[resumen_diario] padre fecha=%s clientes=%s', fecha, encolados)
    return {'fecha': fecha.isoformat(), 'clientes': encolados}


@shared_task(name='core.tasks.resumen_diario_cliente')
def resumen_diario_cliente(cliente_id: int, fecha_iso: str):
    """Calcula filas (fecha, cliente, curso) de un cliente."""
    from core.analitica.resumen_diario_service import actualizar_resumen_cliente

    fecha = date.fromisoformat(fecha_iso)
    n = actualizar_resumen_cliente(cliente_id, fecha)
    return {'cliente_id': cliente_id, 'fecha': fecha_iso, 'cursos': n}