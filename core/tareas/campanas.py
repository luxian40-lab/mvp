"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task(name='core.tasks.correlacionar_alertas_territoriales')
def correlacionar_alertas_territoriales():
    """Agrupa señales de la ventana en alertas y reintenta el lake si quedó outbox."""
    from core.agentes.event_engine import correr_correlacion_territorial

    out = correr_correlacion_territorial()
    logger.info(
        'alertas_territoriales lake_flush=%s alertas=%s',
        out['lake_flush'],
        out['alertas'],
    )
    return out


@shared_task(name='core.tasks.reenganche_inactivos_diario')
def reenganche_inactivos_diario():
    """Reenganche de inactivos. Con REENGANCHE_INACTIVOS_ENABLED en false devuelve 0."""
    from core.campanas.reenganche_inactivos import ejecutar

    n = ejecutar()
    logger.info('[Celery] Reenganche inactivos: %s', n)
    return n


@shared_task(name='core.tasks.reenganche_drip_content_diario')
def reenganche_drip_content_diario():
    """
    Reenganche diario por Graph. Con META_REENGANCHE_ENABLED en false no envía.
    """
    try:
        from core.campanas.reenganche_meta import ejecutar

        resultado = ejecutar()
        logger.info('[Celery] Reenganche drip: %s', resultado)
        return resultado
    except Exception as e:
        logger.error(f"[Celery] Error en reenganche drip: {e}")
        return {'error': str(e)}
@shared_task(name='core.tasks.enviar_campanas_programadas')
def enviar_campanas_programadas():
    """
    Busca campañas programadas pendientes y las ejecuta.
    Se ejecuta cada 5 minutos vía Celery Beat.
    """
    try:
        from core.models import Campana

        ahora = timezone.now()
        campanas_pendientes = Campana.objects.filter(
            ejecutada=False,
            fecha_programada__isnull=False,
            fecha_programada__lte=ahora,
        )

        count = campanas_pendientes.count()
        if count == 0:
            return 'Sin campañas pendientes'

        logger.info(f"[Celery] Procesando {count} campañas programadas")
        for campana in campanas_pendientes:
            ejecutar_campana_async.delay(campana.id)

        return f'{count} campañas encoladas'

    except Exception as e:
        logger.error(f"[Celery] Error procesando campañas programadas: {e}")
        return f'Error: {e}'


@shared_task(name='core.tasks.ejecutar_campana_async', bind=True, max_retries=2, default_retry_delay=60, time_limit=3600, soft_time_limit=3300)
def ejecutar_campana_async(self, campana_id):
    """
    Ejecuta una campaña específica de forma asíncrona (misma lógica que el admin).
    """
    try:
        from core.models import Campana
        from core.services import ejecutar_campana_servicio

        campana = Campana.objects.get(pk=campana_id)
        logger.info(f"[Celery] Ejecutando campaña {campana_id}")
        resultado = ejecutar_campana_servicio(campana)
        logger.info(f"[Celery] Campaña {campana_id} completada: {resultado}")
        return resultado

    except Exception as exc:
        logger.error(f"[Celery] Error ejecutando campaña {campana_id}: {exc}")
        raise self.retry(exc=exc)

@shared_task(name='core.tasks.sincronizar_plantillas_meta')
def sincronizar_plantillas_meta():
    """Poll de plantillas Meta en PENDING / IN_APPEAL. No toca Twilio."""
    from core.canal.meta_waba import sincronizar_pendientes

    n = sincronizar_pendientes()
    logger.info('plantillas_meta_sync n=%s', n)
    return n


@shared_task(name='core.tasks.sincronizar_catalogo_plantillas_meta')
def sincronizar_catalogo_plantillas_meta():
    """Catálogo del WABA cada 30 minutos. No envía mensajes ni borra filas."""
    from core.canal.meta_waba import sincronizar_catalogo_meta

    resultado = sincronizar_catalogo_meta()
    logger.info('plantillas_meta_catalogo ok=%s resumen=%s', resultado.get('ok'), resultado.get('resumen'))
    return resultado.get('resumen') or {}


@shared_task(name='core.tasks.latido_beat')
def latido_beat():
    """El beat escribe un latido cada minuto. Si falta 3 min, Infra lo muestra."""
    from core.analitica.health_deep import escribir_latido

    escribir_latido()


@shared_task(name='core.tasks.enviar_campanas_meta_programadas')
def enviar_campanas_meta_programadas():
    """Lanza campañas Meta cuya fecha ya llegó. Con el flag apagado no envía."""
    from django.conf import settings
    from django.utils import timezone

    from core.canal.meta_waba import encolar_campana_meta
    from core.campanas.models_campana_meta import CampanaMeta

    from core.campanas.campana_audiencia import marcar_programadas_sin_aprobacion

    marcar_programadas_sin_aprobacion()
    if not getattr(settings, 'META_CAMPANAS_V2_ENABLED', False):
        return 0
    ahora = timezone.now()
    ids = CampanaMeta.objects.filter(
        fecha_programada__lte=ahora, ejecutada=False, pausada=False,
    ).values_list('id', flat=True)[:20]
    for campana_id in ids:
        encolar_campana_meta(campana_id)
    return len(ids)


@shared_task(name='core.tasks.ejecutar_campana_meta_async', bind=True, max_retries=1, default_retry_delay=60, time_limit=3600, soft_time_limit=3300)
def ejecutar_campana_meta_async(self, campana_id):
    from core.canal.meta_waba import ejecutar_campana_meta
    from core.campanas.models_campana_meta import CampanaMeta

    try:
        campana = CampanaMeta.objects.select_related('plantilla', 'grupo').get(pk=campana_id)
        return ejecutar_campana_meta(campana)
    except Exception as exc:
        logger.error('campana_meta_async_fail id=%s err=%s', campana_id, exc)
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.vencer_outbox_enviando')
def vencer_outbox_enviando():
    """ENVIANDO viejo pasa a INCIERTO. Con el flag apagado no toca filas."""
    from core.models.outbox_envio import vencer_enviando

    n = vencer_enviando()
    if n:
        logger.info('outbox_envio_vencidas=%s', n)
    return n
