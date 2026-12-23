"""Tareas Celery por dominio (R4). Nombres estables core.tasks.*."""
from __future__ import annotations

import logging

from celery import Task, shared_task
from redis.exceptions import LockError
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

@shared_task(name='core.tasks.procesar_respuesta_estudiante', bind=True, max_retries=3, default_retry_delay=60)
def procesar_respuesta_estudiante(self, estudiante_id, mensaje, media_url=None):
    """
    Procesa la respuesta de un estudiante de forma asíncrona.
    Llamada desde el webhook de WhatsApp.
    """
    try:
        from core.models import Estudiante
        estudiante = Estudiante.objects.get(id=estudiante_id)
        logger.info(f"[Celery] Procesando respuesta de {estudiante.nombre}: {mensaje[:50]}...")

        # Delegar al handler correspondiente según estado
        from core.onboarding_handler import manejar_mensaje_estudiante
        resultado = manejar_mensaje_estudiante(estudiante, mensaje, media_url=media_url)
        logger.info(f"[Celery] Respuesta procesada para {estudiante.nombre}")
        return resultado

    except Exception as exc:
        logger.error(f"[Celery] Error procesando respuesta estudiante {estudiante_id}: {exc}")
        raise self.retry(exc=exc)
def _datos_webhook(args):
    payload = args[0] if args and isinstance(args[0], dict) else {}
    return payload


def _log_fallo_definitivo(canal: str, args) -> None:
    """Sin teléfono en claro y sin mensaje al usuario."""
    from core.conversacion.locks import telefono_hash
    from core.agentes.nati import normalizar_telefono_whatsapp

    from core.canal.webhook_evento import external_id_de_payload

    payload = _datos_webhook(args)
    telefono = normalizar_telefono_whatsapp(str(payload.get('From') or ''))
    logger.error(
        'webhook_tarea_fallo_definitivo canal=%s external_id=%s telefono_hash=%s',
        canal,
        external_id_de_payload(payload),
        telefono_hash(telefono),
    )


def _guardar_webhook_fallido(task, exc, args, kwargs) -> None:
    """Persiste el fallo para poder reprocesarlo. El payload queda solo para staff."""
    import json

    from core.canal.webhook_evento import WebhookFallido, external_id_de_payload

    datos = _datos_webhook(args)
    external_id = external_id_de_payload(datos)
    kwargs_limpios = {}
    if isinstance(kwargs, dict) and 'forzar_canal' in kwargs:
        kwargs_limpios['forzar_canal'] = bool(kwargs.get('forzar_canal'))
    try:
        json.dumps(datos)
        cuerpo = datos
    except TypeError:
        cuerpo = json.loads(json.dumps(datos, default=str))
    try:
        WebhookFallido.objects.create(
            canal=getattr(task, 'canal', '') or '',
            external_id=external_id,
            payload={
                'tarea': getattr(task, 'name', '') or '',
                'datos': cuerpo,
                'kwargs': kwargs_limpios,
            },
            error=str(exc)[:4000],
        )
    except Exception:
        logger.exception(
            'webhook_fallido_no_guardado canal=%s external_id=%s',
            getattr(task, 'canal', ''),
            external_id,
        )


def _cortar_reentregas(task, datos, kwargs=None) -> bool:
    """True en la tercera reentrega del broker: no corre el cuerpo.

    Los retry() por candado no cuentan: solo delivery_info['redelivered'].
    """
    from core.conversacion.locks import ENTREGA_TOPE, contar_entrega
    from core.canal.webhook_evento import external_id_de_payload

    info = getattr(getattr(task, 'request', None), 'delivery_info', None) or {}
    if not isinstance(info, dict) or info.get('redelivered') is not True:
        return False
    datos = datos if isinstance(datos, dict) else {}
    ext = external_id_de_payload(datos)
    n = contar_entrega(getattr(task, 'canal', '') or '', ext)
    if n < ENTREGA_TOPE:
        return False
    logger.error(
        'webhook_reentregas_excedidas canal=%s external_id=%s entrega=%s',
        getattr(task, 'canal', ''),
        ext,
        n,
    )
    _guardar_webhook_fallido(task, 'reentregas_excedidas', [datos], kwargs or {})
    return True


def _aviso_flood_texto(telefono):
    from core.conversacion.antiflood import AVISO_FLOOD
    from core.canal.envios import enviar_whatsapp

    enviar_whatsapp(telefono, AVISO_FLOOD)


def _aviso_flood_meta(telefono, inbound):
    from core.conversacion.antiflood import AVISO_FLOOD
    from core.sandbox_menu import enviar_texto_sandbox

    enviar_texto_sandbox(
        telefono,
        str((inbound or {}).get('To') or ''),
        AVISO_FLOOD,
        agente='antiflood',
    )


def _frenar_flood(telefono, avisar) -> bool:
    from core.conversacion.antiflood import flood_excedido

    descartar, unico = flood_excedido(telefono)
    if not descartar:
        return False
    if unico:
        try:
            avisar()
        except Exception:
            logger.exception('flood_aviso_no_salio')
    return True


def _soltar_bandeja_si_fallo(task, args, exc):
    from core.conversacion.bandeja_entrada import FueraDeTurno, soltar_turno_fallido
    from core.canal.webhook_evento import external_id_de_payload

    if isinstance(exc, FueraDeTurno):
        return
    datos = args[0] if args else {}
    if not isinstance(datos, dict):
        return
    soltar_turno_fallido(getattr(task, 'canal', '') or '', external_id_de_payload(datos))


def _omitir_bandeja(canal, datos):
    from core.conversacion.bandeja_entrada import omitir_turno
    from core.canal.webhook_evento import external_id_de_payload

    if isinstance(datos, dict):
        omitir_turno(canal, external_id_de_payload(datos))


def _bajo_turno(canal, datos, telefono, aplicar):
    from core.conversacion.bandeja_entrada import aplicar_con_turno
    from core.canal.webhook_evento import external_id_de_payload

    ext = external_id_de_payload(datos if isinstance(datos, dict) else {})
    return aplicar_con_turno(canal, ext, telefono, aplicar)


def _reintentar_si_lock(task, exc):
    from celery.exceptions import SoftTimeLimitExceeded

    from core.conversacion.salida_usuario import mensaje_ya_salio

    from core.conversacion.bandeja_entrada import FueraDeTurno

    if isinstance(exc, FueraDeTurno):
        espera = min(2 ** task.request.retries, 30)
        raise task.retry(exc=exc, countdown=espera)
    if isinstance(exc, SoftTimeLimitExceeded):
        if mensaje_ya_salio():
            logger.error(
                'webhook_soft_timeout_tras_envio canal=%s no_reintenta=1',
                getattr(task, 'canal', ''),
            )
        raise exc
    if not isinstance(exc, LockError):
        raise exc
    espera = min(2 ** task.request.retries, 30)
    raise task.retry(exc=exc, countdown=espera)


class _TareaWebhook(Task):
    canal = 'twilio'
    abstract = True

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        _log_fallo_definitivo(self.canal, args)
        _guardar_webhook_fallido(self, exc, args, kwargs)
        _soltar_bandeja_si_fallo(self, args, exc)


class _TareaWebhookMeta(_TareaWebhook):
    canal = 'meta'


_WEBHOOK_TASK = dict(
    bind=True,
    max_retries=8,
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=45,
    time_limit=60,
    ignore_result=True,
)


@shared_task(name='core.tasks.procesar_bot_comercial_webhook_async', base=_TareaWebhook, **_WEBHOOK_TASK)
def procesar_bot_comercial_webhook_async(self, post_data: dict, forzar_canal: bool = False):
    """Nat fuera del request. El candado es por teléfono; si no se obtiene, reintenta."""
    import importlib

    _procesar_bot_comercial_twilio_webhook = importlib.import_module(
        'core.bot_comercial.webhook',
    )._procesar_bot_comercial_twilio_webhook
    from core.conversacion.locks import telefono_lock
    from core.agentes.nati import normalizar_telefono_whatsapp

    from core.conversacion.salida_usuario import reset_mensaje_salio

    reset_mensaje_salio()
    if _cortar_reentregas(self, post_data, {'forzar_canal': forzar_canal}):
        _omitir_bandeja(self.canal, post_data)
        return None
    telefono = normalizar_telefono_whatsapp(str((post_data or {}).get('From') or '')) or 'sin-telefono'
    if _frenar_flood(telefono, lambda: _aviso_flood_texto(telefono)):
        _omitir_bandeja(self.canal, post_data)
        return None
    try:
        with telefono_lock(telefono):
            logger.info(
                "[Celery] Webhook Nat | sid=%s | forzar=%s",
                (post_data or {}).get('MessageSid', ''),
                forzar_canal,
            )
            from core.canal.wa_canal import CANAL_TWILIO, canal_webhook

            def _cuerpo():
                with canal_webhook(CANAL_TWILIO):
                    return _procesar_bot_comercial_twilio_webhook(post_data, forzar_canal=forzar_canal)

            return _bajo_turno(self.canal, post_data, telefono, _cuerpo)
    except Exception as exc:
        _reintentar_si_lock(self, exc)


@shared_task(name='core.tasks.procesar_statuses_meta_async', bind=True, max_retries=2, default_retry_delay=15, acks_late=True, soft_time_limit=20, time_limit=30)
def procesar_statuses_meta_async(self, statuses):
    """Statuses de Meta fuera del request. Varios por mensaje; no se deduplican."""
    from core.canal.meta_estados import aplicar_statuses

    return aplicar_statuses(statuses)


@shared_task(name='core.tasks.procesar_sandbox_meta_async', base=_TareaWebhookMeta, **_WEBHOOK_TASK)
def procesar_sandbox_meta_async(self, inbound: dict):
    """Una tarea por mensaje de la línea Meta. time_limit 60 < candado 90."""
    from core.conversacion.locks import telefono_lock
    from core.agentes.nati import normalizar_telefono_whatsapp
    from core.views import _aplicar_sandbox_menu

    from core.conversacion.salida_usuario import reset_mensaje_salio

    reset_mensaje_salio()
    if _cortar_reentregas(self, inbound):
        _omitir_bandeja(self.canal, inbound)
        return None
    telefono = normalizar_telefono_whatsapp(str((inbound or {}).get('From') or '')) or 'sin-telefono'
    if _frenar_flood(telefono, lambda: _aviso_flood_meta(telefono, inbound)):
        _omitir_bandeja(self.canal, inbound)
        return None
    try:
        with telefono_lock(telefono):
            logger.info("[Celery] Línea Meta | sid=%s", (inbound or {}).get('MessageSid', ''))
            from core.canal.wa_canal import CANAL_META, canal_webhook

            def _cuerpo():
                with canal_webhook(CANAL_META):
                    return _aplicar_sandbox_menu(inbound)

            return _bajo_turno(self.canal, inbound, telefono, _cuerpo)
    except Exception as exc:
        _reintentar_si_lock(self, exc)


@shared_task(name='core.tasks.procesar_twilio_webhook_async', base=_TareaWebhook, **_WEBHOOK_TASK)
def procesar_twilio_webhook_async(self, post_data: dict):
    """Webhook Twilio educativo en Celery. No toca el cuerpo del procesador."""
    from core.conversacion.locks import telefono_lock
    from core.agentes.nati import normalizar_telefono_whatsapp
    from core.views import _procesar_twilio_webhook

    from core.conversacion.salida_usuario import reset_mensaje_salio

    reset_mensaje_salio()
    if _cortar_reentregas(self, post_data):
        _omitir_bandeja(self.canal, post_data)
        return None
    telefono = normalizar_telefono_whatsapp(str((post_data or {}).get('From') or '')) or 'sin-telefono'
    if _frenar_flood(telefono, lambda: _aviso_flood_texto(telefono)):
        _omitir_bandeja(self.canal, post_data)
        return None
    try:
        with telefono_lock(telefono):
            logger.info("[Celery] Webhook Twilio educativo | sid=%s", (post_data or {}).get('MessageSid', ''))
            from core.canal.twilio_puerta import aplicar_puerta_twilio
            from core.canal.wa_canal import CANAL_TWILIO, canal_webhook

            def _cuerpo():
                if aplicar_puerta_twilio(post_data) != 'seguir':
                    return None
                with canal_webhook(CANAL_TWILIO):
                    return _procesar_twilio_webhook(post_data)

            return _bajo_turno(self.canal, post_data, telefono, _cuerpo)
    except Exception as exc:
        _reintentar_si_lock(self, exc)


@shared_task(name='core.tasks.ejecutar_llm_turno_whatsapp_async', bind=True, max_retries=2, default_retry_delay=15, acks_late=True, soft_time_limit=55, time_limit=70)
def ejecutar_llm_turno_whatsapp_async(
    self,
    *,
    modelo: str,
    messages: list,
    max_out: int,
    telefono: str,
    agente: str = '',
    from_number: str = '',
    temperature=None,
    post_asesor: bool = False,
    body: str = '',
    derivado: bool = False,
    agente_secundario: str = '',
    phone_id: str = '',
):
    """G4: completa el chat en cola llm y envía la respuesta por sandbox/Meta.

    Con post_asesor=True usa el mismo cierre/cupo/ficha que el camino sync.
    phone_id: línea del turno que encoló. El worker no hereda el ContextVar.
    """
    from django.conf import settings

    from core.canal.sandbox_canal import canal_sandbox_meta, salida_por_phone_id
    from core.conversacion.locks import telefono_lock
    from core.agentes.nati import normalizar_telefono_whatsapp
    from core.agentes.openai_compat import cliente_openai, completar_chat, contexto_uso_llm

    tel = normalizar_telefono_whatsapp(str(telefono or '')) or str(telefono or '')
    try:
        with telefono_lock(tel or 'sin-telefono'):
            api_key = (getattr(settings, 'OPENAI_API_KEY', None) or '').strip()
            if not api_key:
                logger.warning('llm_turno sin OPENAI_API_KEY agente=%s', agente)
                return None
            token = contexto_uso_llm(telefono=tel, agente=agente or 'llm_diferido')
            try:
                texto = completar_chat(
                    cliente_openai(api_key),
                    modelo,
                    messages,
                    max_out,
                    temperature,
                )
            finally:
                token.var.reset(token)
            if not (texto or '').strip():
                if post_asesor and (body or '').strip():
                    from core.agentes.sandbox_agentes import _respuesta_si_falla

                    texto = _respuesta_si_falla(agente or 'coach', body)
                else:
                    return None
            with salida_por_phone_id(phone_id or ''), canal_sandbox_meta():
                if post_asesor:
                    from core.lineas.principal.asesores import finalizar_turno_asesor_llm

                    return finalizar_turno_asesor_llm(
                        telefono=tel,
                        from_number=from_number or '',
                        agente=agente or 'coach',
                        body=body or '',
                        texto=texto,
                        derivado=bool(derivado),
                        agente_secundario=agente_secundario or '',
                    )
                from core.lineas.envio import enviar_sandbox

                return enviar_sandbox(
                    tel,
                    texto,
                    from_number=from_number or None,
                    agente_evento=agente or 'llm_diferido',
                )
    except Exception as exc:
        _reintentar_si_lock(self, exc)
@shared_task(name='core.tasks.continuar_entrega_marcada_async', bind=True, max_retries=2, default_retry_delay=5, acks_late=True, soft_time_limit=55, time_limit=60)
def continuar_entrega_marcada_async(self, canal: str, texto: str = '', desde_idx: int = 0, **kwargs):
    """Continúa un mensaje partido tras una pausa DELAY, sin sleep en el worker (G3)."""
    from core.conversacion.locks import telefono_lock
    from core.agentes.nati import normalizar_telefono_whatsapp

    telefono_raw = (
        kwargs.get('to')
        or kwargs.get('telefono_limpio')
        or kwargs.get('msg_from')
        or ''
    )
    telefono = normalizar_telefono_whatsapp(str(telefono_raw)) or str(telefono_raw) or 'sin-telefono'
    from core.lineas.entrega_generacion import entrega_vigente, fijar_generacion

    fijar_generacion(kwargs.get('generacion'))
    if not entrega_vigente(telefono, kwargs.get('generacion')):
        logger.info('entrega_marcada_obsoleta tel=%s gen=%s', telefono, kwargs.get('generacion'))
        return None
    try:
        with telefono_lock(telefono):
            if canal == 'meta':
                from core.canal.sandbox_canal import canal_sandbox_meta, salida_por_phone_id
                from core.lineas.envio import _enviar_partes_marcadas

                with salida_por_phone_id(kwargs.get('phone_id') or ''), canal_sandbox_meta():
                    return _enviar_partes_marcadas(
                        kwargs.get('to') or telefono,
                        texto,
                        media_url=kwargs.get('media_url'),
                        canal_evento=kwargs.get('canal_evento') or 'whatsapp_sandbox',
                        agente_evento=kwargs.get('agente_evento') or '',
                        desde_idx=int(desde_idx or 0),
                    )
            if canal == 'twilio_marcado':
                from core.lineas.entrega import enviar_marcado

                def _seguir():
                    return enviar_marcado(
                        kwargs.get('msg_from') or telefono,
                        kwargs.get('telefono_limpio') or telefono,
                        texto,
                        registro=kwargs.get('registro') or 'segmentos',
                        desde_idx=int(desde_idx or 0),
                    )

                if kwargs.get('meta'):
                    from core.canal.sandbox_canal import canal_sandbox_meta, salida_por_phone_id

                    with salida_por_phone_id(kwargs.get('phone_id') or ''), canal_sandbox_meta():
                        return _seguir()
                return _seguir()
            if canal == 'paso':
                from core.lineas.envio import enviar_respuesta_linea
                from core.lineas.paso import _entregar_paso
                from core.models import Estudiante

                est = Estudiante.objects.filter(pk=kwargs.get('estudiante_id')).first()
                if not est:
                    logger.warning('continuar_entrega paso sin estudiante id=%s', kwargs.get('estudiante_id'))
                    return None
                return _entregar_paso(
                    est,
                    kwargs.get('msg_from') or telefono,
                    texto,
                    enviar_respuesta_linea,
                    desde_idx=int(desde_idx or 0),
                )
            logger.warning('continuar_entrega canal desconocido=%s', canal)
            return None
    except LockError as exc:
        _reintentar_si_lock(self, exc)

