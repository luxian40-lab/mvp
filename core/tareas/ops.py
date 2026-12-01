"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task(name='core.tasks.actualizar_gamificacion_async', bind=True, max_retries=2, default_retry_delay=10)
def actualizar_gamificacion_async(self, estudiante_id, puntos, razon):
    """
    Actualiza puntos de gamificación de forma asíncrona.
    """
    try:
        from core.models import Estudiante
        from core.gamificacion import PerfilGamificacion

        estudiante = Estudiante.objects.get(id=estudiante_id)
        perfil, _ = PerfilGamificacion.objects.get_or_create(estudiante=estudiante)
        subio_nivel = perfil.agregar_puntos(puntos=puntos, razon=razon)

        logger.info(f"[Celery] Gamificación actualizada: {estudiante.nombre} +{puntos} pts ({razon})")

        if subio_nivel:
            logger.info(f"[Celery] 🎉 {estudiante.nombre} subió a nivel {perfil.nivel}!")

        return {'subio_nivel': subio_nivel, 'nivel': perfil.nivel, 'puntos_totales': perfil.puntos_totales}

    except Exception as exc:
        logger.error(f"[Celery] Error actualizando gamificación para {estudiante_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.enviar_notificacion_async', bind=True, max_retries=3, default_retry_delay=30)
def enviar_notificacion_async(self, telefono, mensaje, media_url=None):
    """
    Envía una notificación WhatsApp de forma asíncrona.
    """
    try:
        from core.canal.whatsapp_service import enviar_mensaje_whatsapp
        resultado = enviar_mensaje_whatsapp(telefono, mensaje, media_url=media_url)
        logger.info(f"[Celery] Notificación enviada a {telefono}: {mensaje[:50]}...")
        return resultado

    except Exception as exc:
        logger.error(f"[Celery] Error enviando notificación a {telefono}: {exc}")
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.enviar_archivo_modulo_async', bind=True, max_retries=2, default_retry_delay=30)
def enviar_archivo_modulo_async(self, telefono, archivo_id):
    """
    Envía un archivo multimedia de módulo por WhatsApp de forma asíncrona.
    """
    try:
        from core.analitica.models_extras import ArchivoModulo
        from core.canal.whatsapp_service import enviar_archivo_modulo_whatsapp

        archivo = ArchivoModulo.objects.get(id=archivo_id)
        resultado = enviar_archivo_modulo_whatsapp(telefono, archivo)

        if resultado.get('success'):
            logger.info(f"[Celery] Archivo '{archivo.titulo}' enviado a {telefono}")
        else:
            logger.error(f"[Celery] Error enviando archivo '{archivo.titulo}': {resultado.get('response')}")

        return resultado

    except Exception as exc:
        logger.error(f"[Celery] Error enviando archivo {archivo_id} a {telefono}: {exc}")
        raise self.retry(exc=exc)

@shared_task(name='core.tasks.enviar_reporte_clientes_semanal')
def enviar_reporte_clientes_semanal():
    """Lunes 08:00 America/Bogota. No envía si EKI_REPORTE_CLIENTES_EMAIL está vacío."""
    from core.reporte_clientes import enviar_reporte_clientes

    return enviar_reporte_clientes()


@shared_task(name='core.tasks.generar_reporte_actividad')
def generar_reporte_actividad():
    """
    Genera un reporte de actividad periódico.
    Se ejecuta cada hora vía Celery Beat.
    """
    try:
        from core.models import ProgresoEstudiante, WhatsappLog

        ahora = timezone.now()
        hace_1h = ahora - timezone.timedelta(hours=1)

        mensajes = WhatsappLog.objects.filter(fecha__gte=hace_1h)
        mensajes_hora = mensajes.count()
        estudiantes_activos = (
            mensajes.filter(estudiante__isnull=False).values('estudiante').distinct().count()
        )
        progreso_hora = ProgresoEstudiante.objects.filter(
            fecha_ultimo_avance__gte=hace_1h
        ).count()

        reporte = {
            'timestamp': ahora.isoformat(),
            'mensajes_hora': mensajes_hora,
            'estudiantes_activos': estudiantes_activos,
            'progreso_actualizado': progreso_hora,
        }

        logger.info(f"[Celery] Reporte actividad: {reporte}")
        return reporte

    except Exception as e:
        logger.error(f"[Celery] Error generando reporte de actividad: {e}")
        return {'error': str(e)}


@shared_task(name='core.tasks.limpiar_logs_antiguos')
def limpiar_logs_antiguos():
    """
    Purga eventos de webhook (> 10 días), fallidos (> 10 días) y eventos Meta (> 30 días).
    WhatsappLog no se borra: su retención es decisión aparte.
    Se ejecuta a las 2 AM vía Celery Beat.
    """
    try:
        from core.canal.webhook_evento import purgar_eventos_procesados, purgar_webhooks_fallidos
        from core.canal.models_meta_webhook import MetaWebhookEvento

        eventos = purgar_eventos_procesados(10)
        fallidos = purgar_webhooks_fallidos(10)
        meta_limite = timezone.now() - timezone.timedelta(days=30)
        meta_viejos, _ = MetaWebhookEvento.objects.filter(recibido_en__lt=meta_limite).delete()

        logger.info(
            "[Celery] Limpieza de logs: %s eventos webhook (> 10 días), %s fallidos (> 10 días), %s eventos Meta (> 30 días)",
            eventos,
            fallidos,
            meta_viejos,
        )
        return f'{eventos} eventos webhook; {fallidos} fallidos; {meta_viejos} eventos Meta'

    except Exception as e:
        logger.error(f"[Celery] Error limpiando logs: {e}")
        return f'Error: {e}'


@shared_task(name='core.tasks.enviar_email_org_admin_async', bind=True, max_retries=2, default_retry_delay=30)
def enviar_email_org_admin_async(self, estudiante_id, asunto, mensaje_html):
    """
    Envía email al admin de la organización del estudiante, de forma asíncrona.
    """
    try:
        from django.core.mail import send_mail
        from django.conf import settings as django_settings
        from core.models import Estudiante

        estudiante = Estudiante.objects.select_related('cliente').get(id=estudiante_id)
        cliente = estudiante.cliente
        if not cliente or not getattr(cliente, 'email', None):
            return 'Sin email de cliente'

        send_mail(
            subject=f"[eki] {asunto}",
            message='',
            html_message=mensaje_html,
            from_email=getattr(django_settings, 'DEFAULT_FROM_EMAIL', 'noreply@eki.com'),
            recipient_list=[cliente.email],
            fail_silently=True,
        )
        logger.info(f"[Celery] 📧 Email enviado a {cliente.email}: {asunto}")
        return f'Email enviado a {cliente.email}'

    except Exception as exc:
        logger.error(f"[Celery] Error enviando email para estudiante {estudiante_id}: {exc}")
        raise self.retry(exc=exc)

