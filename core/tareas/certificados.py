"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task(name='core.tasks.generar_certificado_async', bind=True, max_retries=3, default_retry_delay=30)
def generar_certificado_async(self, certificado_id):
    """Pinta el diploma HD (PNG maestro + PDF A4 + copia WA) y lo envía."""
    try:
        from core.certificados.models_certificados import Certificado
        from core.certificados.certificado_service import (
            enviar_certificado_whatsapp,
            generar_y_guardar_certificado,
        )

        certificado = Certificado.objects.select_related(
            'estudiante', 'curso',
        ).get(id=certificado_id)

        logger.info(
            '[Celery] Generando certificado para %s - %s',
            certificado.estudiante.nombre,
            certificado.curso.nombre,
        )

        if not generar_y_guardar_certificado(certificado):
            logger.error('[Celery] Error generando certificado %s', certificado.id)
            return False

        certificado.refresh_from_db()
        enviado = enviar_certificado_whatsapp(certificado)
        logger.info(
            '[Celery] Certificado %s generado OK enviar=%s',
            certificado.id,
            enviado,
        )
        return True

    except Exception as exc:
        logger.error(f"[Celery] Error generando certificado {certificado_id}: {exc}")
        raise self.retry(exc=exc)

