import logging

from django.conf import settings
from django.http import HttpResponse

from ..conversacion.intent_detector import detect_intent
from ..models import Estudiante, WhatsappLog
from ..conversacion.response_templates import get_response_for_intent
from ..canal.envios import enviar_whatsapp

logger = logging.getLogger(__name__)

def _sandbox_inbound_repetido(inbound) -> bool:
    """Meta reintenta si tardamos: el mismo wamid no debe responder ni gastar cupo dos veces."""
    sid = str(inbound.get('MessageSid') or '').strip()
    if not sid:
        return False
    try:
        from django.core.cache import cache

        if cache.add(f'sandbox_in:{sid}', 1, timeout=6 * 3600):
            return False
    except Exception:
        logger.exception('sandbox_dedupe_cache_fail')
        return False
    logger.info('sandbox_inbound_duplicado sid=%s', sid)
    return True

def _encolar_sandbox_si_async(inbound) -> bool:
    """Una tarea Celery por mensaje si SANDBOX_CELERY_ASYNC=true.

    Si Redis no acepta la tarea, la excepción sube. El webhook conserva
    los reclamos ya encolados, suelta el que falló y los que no alcanzó
    a encolarse, y responde 500. No hay fallback síncrono.
    """
    if not getattr(settings, 'SANDBOX_CELERY_ASYNC', False):
        return False
    from core.tasks import procesar_sandbox_meta_async

    procesar_sandbox_meta_async.delay(dict(inbound))
    return True

def _aplicar_sandbox_menu(data):
    """Menú agentes | cursos del sandbox Meta. No toca WABA Twilio de producción.

    Graph responde por el phone number id al que escribieron. Si no es una
    línea configurada, sigue la principal.

    Un turno de Meta corre entero aquí, dentro de su línea: no se reencola a
    las tareas del canal Twilio, que aplican la puerta del aula y pierden la línea.
    """
    from core.conversacion.transcripcion_turno import un_turno
    from core.canal.meta_inbound import traza_inbound
    from core.canal.sandbox_canal import phone_ids_meta, salida_por_phone_id

    pnid = ''
    if isinstance(data, dict):
        candidato = str(data.get('_eki_phone_number_id') or '').strip()
        if candidato in phone_ids_meta():
            pnid = candidato
    with salida_por_phone_id(pnid), un_turno():
        with _estado_de_la_linea(data), traza_inbound(data):
            return _aplicar_sandbox_menu_cuerpo(data)
    return HttpResponse('OK')


def _estado_de_la_linea(data):
    """El estado que deje este turno queda también en la fila de la línea que lo recibió."""
    from core.conversacion.estado_linea import en_linea
    from core.agentes.nati import normalizar_telefono_whatsapp
    from core.canal.sandbox_canal import inbound_es_meta, phone_id_de_salida
    from core.canal.utils_telefono import estudiante_por_telefono

    es_meta = isinstance(data, dict) and inbound_es_meta(data)
    telefono = normalizar_telefono_whatsapp(str(data.get('From', '') or '')) if es_meta else ''
    phone_id = phone_id_de_salida() if es_meta else ''
    return en_linea(phone_id, lambda: estudiante_por_telefono(telefono) if telefono else None)


def _aplicar_sandbox_menu_cuerpo(data):
    from core.canal.meta_inbound import TEXTO_TIPO_NO_SOPORTADO, marcar_resultado
    from core.canal.sandbox_canal import (
        canal_sandbox_si_meta,
        es_inbound_twilio_http,
        inbound_es_meta,
        sandbox_via_meta,
        to_es_sandbox,
    )
    from core.sandbox_menu import dispatch_sandbox_menu, sandbox_menu_enabled, sandbox_number
    from core.canal.wa_reply_context import reply_from

    if isinstance(data, dict) and data.get('_eki_skip') == 'ignorar':
        marcar_resultado('ignorado', ruta='ignorado')
        return HttpResponse('OK')
    if isinstance(data, dict) and data.get('_eki_skip') == 'tipo_no_soportado':
        from core.canal.meta_inbound import _enviar_texto

        _enviar_texto(data, TEXTO_TIPO_NO_SOPORTADO)
        marcar_resultado('tipo_no_soportado', ruta='tipo_no_soportado')
        return HttpResponse('OK')

    if (
        sandbox_menu_enabled()
        and sandbox_via_meta()
        and es_inbound_twilio_http(data)
        and to_es_sandbox(data)
    ):
        logger.info('sandbox_twilio_inbound_ignorado To=%s (canal=meta)', data.get('To', ''))
        marcar_resultado('ignorado_twilio', ruta='ignorado_twilio')
        return HttpResponse('OK')

    with canal_sandbox_si_meta():
        from core.canal.twilio_puerta import responder_aula_meta

        if inbound_es_meta(data) and responder_aula_meta(data):
            marcar_resultado('aula', ruta='aula')
            return HttpResponse('OK')
        ruta = dispatch_sandbox_menu(data)
        if ruta is None and inbound_es_meta(data):
            # La guarda del reto devuelve None para no caer en asesoría. En Meta
            # nadie más recoge ese None: el curso tiene que atender la respuesta.
            from core.agentes.nati import normalizar_telefono_whatsapp
            from core.lineas.principal.reto_guarda import curso_debe_atender

            tel = normalizar_telefono_whatsapp(str(data.get('From') or ''))
            if curso_debe_atender(tel):
                ruta = 'cursos'
        if ruta is None:
            return None
        if ruta == 'handled':
            return HttpResponse('OK')
        if ruta == 'nat':
            from core.bot_comercial.webhook import _procesar_bot_comercial_twilio_webhook

            try:
                siguio_aqui = inbound_es_meta(data) or not _encolar_bot_comercial_si_async(
                    data, forzar_canal=True,
                )
                if siguio_aqui:
                    _procesar_bot_comercial_twilio_webhook(data, forzar_canal=True)
                    from core.agentes.nati import normalizar_telefono_whatsapp
                    from core.analitica.senal_oficio import anotar_oficio_si_toca

                    tel_nat = normalizar_telefono_whatsapp(str(data.get('From') or ''))
                    if tel_nat:
                        anotar_oficio_si_toca(telefono=tel_nat, oficio='nat')
            except Exception:
                logger.exception('sandbox_nat_proceso_fail')
                try:
                    from core.agentes.nati import normalizar_telefono_whatsapp
                    from core.sandbox_menu import enviar_texto_sandbox

                    tel = normalizar_telefono_whatsapp(str(data.get('From') or ''))
                    destino = str(data.get('To') or sandbox_number())
                    if tel:
                        enviar_texto_sandbox(
                            tel,
                            destino,
                            "El agrónomo no pudo completar esa consulta. "
                            "Escriba de nuevo la pregunta, o *menu* para volver.\n\n"
                            "_*menu* para el menú principal._",
                            agente='sandbox_nat',
                        )
                except Exception:
                    logger.exception('sandbox_nat_fallback_fail')
            return HttpResponse('OK')
        if ruta == 'cursos':
            sb = sandbox_number()
            with reply_from(sb):
                if not inbound_es_meta(data) and _encolar_twilio_edu_si_async(data, reply_from_number=sb):
                    return HttpResponse('OK')
                tw = _procesar_twilio_webhook(data)
                if isinstance(tw, HttpResponse):
                    return tw
            return HttpResponse('OK')
        return None

def _procesar_meta_webhook(payload):
    """Procesa webhooks de Meta WhatsApp (mantiene compatibilidad)"""
    try:
        print("🔵 META: Procesando...")
        entries = payload.get('entry', [])
        
        for entry in entries:
            changes = entry.get('changes', [])
            for change in changes:
                value = change.get('value', {})
                meta_to = (
                    (value.get('metadata') or {}).get('display_phone_number')
                    or (value.get('metadata') or {}).get('phone_number_id')
                    or ''
                )
                
                # Mensajes entrantes
                messages = value.get('messages', [])
                for m in messages:
                    phone = ''
                    try:
                        from core.canal.meta_inbound import (
                            TEXTO_PROBLEMA,
                            TEXTO_TIPO_NO_SOPORTADO,
                            clasificar_mensaje,
                            registrar_mensaje_legacy,
                        )
                        from core.canal.utils_telefono import normalizar_e164_co

                        phone = normalizar_e164_co(m.get('from') or '')
                        info = clasificar_mensaje(m)
                        if info['skip'] == 'ignorar':
                            registrar_mensaje_legacy(m, 'ignorado')
                            continue
                        if info['skip'] == 'tipo_no_soportado':
                            enviar_whatsapp(phone, TEXTO_TIPO_NO_SOPORTADO)
                            registrar_mensaje_legacy(m, 'tipo_no_soportado')
                            continue
                        msg_id = m.get('id')
                        text = info['texto']
                        if info['tipo'] == 'text' and 'text' in m and isinstance(m['text'], dict):
                            text = m['text'].get('body', '') or text

                        WhatsappLog.objects.create(
                            telefono=phone,
                            mensaje=text,
                            mensaje_id=msg_id,
                            tipo='INCOMING'
                        )

                        from core.canal.linea_registrados import (
                            TEXTO_SOLO_REGISTRADOS,
                            debe_cortar,
                            permitir_numero_nuevo,
                        )

                        if not Estudiante.objects.filter(telefono=phone).exists() and (
                            debe_cortar(phone) or not permitir_numero_nuevo(phone)
                        ):
                            enviar_whatsapp(phone, TEXTO_SOLO_REGISTRADOS)
                            registrar_mensaje_legacy(m, 'respondido')
                            continue

                        estudiante, _ = Estudiante.objects.get_or_create(
                            telefono=phone,
                            defaults={'nombre': 'Usuario', 'activo': True, 'cedula': f'META_{phone[-10:]}'}
                        )

                        from core.conversacion.security_handler import verificar_seguridad_completa
                        bloqueado, respuesta_seguridad, estudiante = verificar_seguridad_completa(
                            estudiante,
                            text,
                            telefono=phone,
                            numero_destino=meta_to,
                        )

                        if bloqueado:
                            texto_respuesta = respuesta_seguridad
                        else:
                            intent = detect_intent(text)

                            if intent != 'desconocido':
                                texto_respuesta = get_response_for_intent(
                                    intent,
                                    estudiante.nombre,
                                    estudiante_id=estudiante.id,
                                    mensaje_original=text
                                )
                            else:
                                try:
                                    from ..ai_assistant import responder_con_ia
                                    texto_respuesta = responder_con_ia(text, phone)
                                except Exception as e:
                                    print(f"Error IA: {e}")
                                    texto_respuesta = "Disculpa, tengo problemas técnicos. Vuelve a escribir tu mensaje para continuar."

                        resultado_envio = enviar_whatsapp(phone, texto_respuesta)

                        if resultado_envio.get('success'):
                            WhatsappLog.objects.create(
                                telefono=phone,
                                mensaje=texto_respuesta,
                                mensaje_id=resultado_envio.get('mensaje_id'),
                                tipo='SENT'
                            )
                        from core.canal.planes_linea import explicar_plan

                        plan = explicar_plan(phone)
                        registrar_mensaje_legacy(
                            m,
                            'sin_plan' if not plan.get('activo') else 'respondido',
                        )
                    except Exception:
                        logger.exception('meta_mensaje_legacy_fail')
                        if phone:
                            try:
                                enviar_whatsapp(phone, TEXTO_PROBLEMA)
                            except Exception:
                                logger.exception('meta_mensaje_legacy_fallback_fail')
                        try:
                            registrar_mensaje_legacy(m, 'error', error='Exception')
                        except Exception:
                            logger.exception('meta_mensaje_legacy_evento_fail')
    
    except Exception as e:
        print(f"❌ Error en _procesar_meta_webhook: {str(e)}")
        import traceback
        traceback.print_exc()

from .twilio_transporte import _encolar_twilio_edu_si_async
from .webhook_comercial import _encolar_bot_comercial_si_async
from .webhook_twilio import _procesar_twilio_webhook
