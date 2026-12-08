"""Tareas Celery P4-full (calidad de número, beat horario)."""
from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)


@shared_task(name='core.tasks.sincronizar_numero_wa_estado')
def sincronizar_numero_wa_estado():
    """
    Lee quality_rating y messaging_limit_tier por Graph.
    Con EKI_NUMERO_WA_ESTADO_ENABLED=false no hace nada.
    """
    if not getattr(settings, 'EKI_NUMERO_WA_ESTADO_ENABLED', False):
        return {'habilitado': False, 'leidos': 0}
    from core.canal.numero_wa_sync import sincronizar_todos

    resultado = sincronizar_todos()
    logger.info('[numero_wa_estado] %s', resultado)
    return resultado