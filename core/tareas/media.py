"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

def _curso_ia_cache_key(job_id: str) -> str:
    return f'curso_ia_job:{job_id}'


@shared_task(name='core.tasks.generar_curso_ia_async', bind=True, max_retries=0, soft_time_limit=300, time_limit=360)
def generar_curso_ia_async(self, job_id: str, texto: str, modelo: str):
    """Genera estructura de curso en Celery (evita 504 en nginx)."""
    from django.core.cache import cache
    from core.agentes.utils_ia import generar_estructura_curso_con_ia, validar_estructura_curso

    key = _curso_ia_cache_key(job_id)
    try:
        cache.set(key, {'status': 'running'}, 3600)
        estructura = generar_estructura_curso_con_ia(texto, modelo=modelo)
        ok, errores = validar_estructura_curso(estructura)
        if not ok:
            cache.set(key, {'status': 'error', 'error': ', '.join(errores)}, 3600)
            return {'status': 'error'}
        cache.set(key, {'status': 'ok', 'estructura': estructura}, 3600)
        return {'status': 'ok', 'modulos': len(estructura.get('modulos', []))}
    except Exception as exc:
        logger.exception('[Celery] generar_curso_ia_async job=%s', job_id)
        cache.set(key, {'status': 'error', 'error': str(exc)}, 3600)
        return {'status': 'error', 'error': str(exc)}


@shared_task(name='core.tasks.encode_paso_modulo_media', bind=True, max_retries=1, default_retry_delay=60, soft_time_limit=900, time_limit=1200)
def encode_paso_modulo_media(
    self,
    job_id: str,
    paso_id: int,
    temp_s3_path: str,
    filename: str,
    carpeta: str,
    prefix: str,
):
    """
    Descarga MP4 incoming, ffmpeg en worker, actualiza PasoModulo (evita 504 en Gunicorn).
    """
    from django.core.exceptions import ValidationError
    from django.core.files.storage import default_storage

    import importlib

    guardar_bytes_admin_media_resultado = importlib.import_module(
        'core.admin._common',
    ).guardar_bytes_admin_media_resultado
    from core.curso.media_encode_async import _set_encode_state, _clear_encode_state
    from core.models import PasoModulo

    _set_encode_state(job_id=job_id, paso_id=paso_id, status='running')
    try:
        paso = PasoModulo.objects.get(pk=paso_id)
    except PasoModulo.DoesNotExist:
        logger.warning('[Celery][MediaEncode] paso_id=%s no existe', paso_id)
        if self.request.retries < (self.max_retries or 0):
            raise self.retry(countdown=2)
        _clear_encode_state(job_id=job_id, paso_id=paso_id)
        return {'error': 'paso_not_found'}

    try:
        with default_storage.open(temp_s3_path, 'rb') as fh:
            raw = fh.read()
        resultado = guardar_bytes_admin_media_resultado(
            raw,
            filename,
            carpeta=carpeta,
            prefix=prefix,
            validar_video=True,
        )
        from core.curso.media_pasos_listos import aplicar_resultado_encode_a_paso

        aplicar_resultado_encode_a_paso(paso, resultado)
        try:
            default_storage.delete(temp_s3_path)
        except Exception:
            logger.debug('[Celery][MediaEncode] no se pudo borrar incoming %s', temp_s3_path)
        _clear_encode_state(job_id=job_id, paso_id=paso_id)
        logger.info(
            '[Celery][MediaEncode] paso_id=%s apto=%s activo=%s bytes=%s',
            paso_id,
            paso.media_wa_apto,
            paso.activo,
            resultado.get('bytes'),
        )
        return {'status': 'ok', 'paso_id': paso_id, 'apto': paso.media_wa_apto}
    except ValidationError as exc:
        err = str(exc)
        if hasattr(exc, 'messages'):
            msgs = getattr(exc, 'messages', None)
            if msgs:
                err = msgs[0] if len(msgs) == 1 else ', '.join(msgs)
        logger.warning('[Celery][MediaEncode] paso_id=%s validation: %s', paso_id, err)
        _set_encode_state(job_id=job_id, paso_id=paso_id, status='error', error=err)
        try:
            paso.refresh_from_db()
            paso.media_wa_apto = False
            paso.save(update_fields=['media_wa_apto'])
        except Exception:
            logger.exception('[Celery][MediaEncode] no se pudo marcar no-apto paso_id=%s', paso_id)
        return {'status': 'error', 'error': err}
    except Exception as exc:
        logger.exception('[Celery][MediaEncode] paso_id=%s job=%s', paso_id, job_id)
        err = str(exc)
        if hasattr(exc, 'messages'):
            msgs = getattr(exc, 'messages', None)
            if msgs:
                err = msgs[0] if len(msgs) == 1 else ', '.join(msgs)
        _set_encode_state(job_id=job_id, paso_id=paso_id, status='error', error=err)
        try:
            paso.refresh_from_db()
            paso.media_wa_apto = False
            paso.save(update_fields=['media_wa_apto'])
        except Exception:
            logger.exception('[Celery][MediaEncode] no se pudo marcar no-apto paso_id=%s', paso_id)
        raise self.retry(exc=exc)


@shared_task(name='core.tasks.generar_video_course_engine_async', 
    bind=True,
    queue='course_engine',
    soft_time_limit=900,
    time_limit=1200,
    max_retries=0,
)
def generar_video_course_engine_async(
    self,
    run_id: str,
    cliente_id: int,
    curso_id: int,
    modulo_id: int | None,
    brief: str,
    foco: str = '',
    modo_demo: bool = False,
):
    """Genera MP4 Course Engine (Platzi 16:9) — portal admin."""
    from django.core.cache import cache

    from core.course_engine.portal_api import STUDIO_DEMO_MAX_SEC
    from core.course_engine.video_pilot_generator import FOCO_PILOTO_ERROR1, VideoPilotGenerator

    key = f'ce_video_job:{run_id}'
    cache.set(key, {'status': 'running', 'run_id': run_id, 'modo_demo': modo_demo}, 7200)
    try:
        gen = VideoPilotGenerator()
        target_sec = STUDIO_DEMO_MAX_SEC if modo_demo else 14.0
        runway_dur = 4 if modo_demo else 5
        out = gen.generar(
            cliente_id=cliente_id,
            curso_id=curso_id,
            modulo_id=modulo_id,
            brief=brief,
            foco=foco or FOCO_PILOTO_ERROR1,
            dry_run=False,
            generar_video=True,
            target_sec=target_sec,
            runway_duration_sec=runway_dur,
            modo_demo=modo_demo,
            max_duracion_seg=STUDIO_DEMO_MAX_SEC if modo_demo else None,
        )
        payload = {
            'status': 'ok' if out.paso_wa and out.paso_wa.media_url else 'error',
            'run_id': out.run_id,
            'media_url': (out.paso_wa.media_url if out.paso_wa else '') or '',
            'video_url': (out.paso_wa.media_url if out.paso_wa else '') or '',
            'caption': (out.paso_wa.caption if out.paso_wa else '') or '',
            'errors': out.errors,
            'pasos': out.pasos[-8:],
            'costo_usd': out.costo_real_usd,
            'modo_demo': modo_demo,
            'max_seg': target_sec,
        }
        if payload['status'] != 'ok':
            payload['error'] = '; '.join(out.errors) or 'Generación incompleta'
        cache.set(key, payload, 7200)
        return payload
    except Exception as exc:
        logger.exception('[CE] generar_video_course_engine_async run=%s', run_id)
        cache.set(key, {'status': 'error', 'run_id': run_id, 'error': str(exc)}, 7200)
        raise

