"""Entrega unificada del diploma por la línea (Sender).

Plantilla Meta si hay nombre configurado; si no, imagen de sesión.
Marca `Certificado.enviado_whatsapp` solo cuando Graph confirma éxito.
Vistas y admin reexportan desde `core.views.diploma_meta` (fachada estable).
"""
from __future__ import annotations

import logging
import re

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

_MARCAS_DIPLOMA = (
    '¡tu certificado',
    '¡su certificado',
    'certificado digital está listo',
    '— certificado *',
)
_CODIGO_EN_URL = re.compile(r'certificado_(eki-[A-Za-z0-9-]+)\.(?:png|jpe?g|webp)', re.I)


def es_entrega_diploma(texto: str, media_url: str | None = None) -> bool:
    """True solo si el mensaje es la imagen del diploma, no un video de clase."""
    if not str(media_url or '').strip():
        return False
    t = (texto or '').lower()
    return any(marca in t for marca in _MARCAS_DIPLOMA)


def nombre_plantilla_diploma() -> str:
    """Entorno gana. Si está vacío, el nombre de Configuración Global."""
    env = (getattr(settings, 'META_TEMPLATE_DIPLOMA', '') or '').strip()
    if env:
        return env
    try:
        from core.models import ConfiguracionGlobal
        return (ConfiguracionGlobal.get_solo().meta_plantilla_diploma or '').strip()
    except Exception:
        logger.exception('diploma_entrega_nombre_plantilla')
        return ''


def _diploma_aprobado_en_meta(waba: str, nombre: str) -> bool:
    """Consulta Graph si la fila local aún no refleja esa cuenta."""
    from core.canal.meta_waba import _get, _version, normalizar_estado

    status, data = _get(
        f'https://graph.facebook.com/{_version()}/{waba}/message_templates',
        {'name': nombre, 'limit': 20},
    )
    if status != 200:
        return False
    for item in data.get('data') or []:
        if (item.get('name') or '') != nombre:
            continue
        if normalizar_estado(str(item.get('status') or '')) == 'APPROVED':
            return True
    return False


def _diploma_aprobado_en(phone_id: str) -> bool:
    """La plantilla del diploma no cruza de cuenta. Sin ella, la línea 1 sigue entregando."""
    pid = (phone_id or '').strip()
    nombre = nombre_plantilla_diploma()
    if not pid or not nombre:
        return False

    def _local_o_meta():
        from core.campanas.models_campana_meta import PlantillaMeta
        from core.lineas.campana import waba_de_linea

        waba = (waba_de_linea(pid) or '').strip()
        if not waba:
            return False
        if PlantillaMeta.objects.filter(
            meta_name=nombre,
            estado='APPROVED',
            activa=True,
            waba_id=waba,
        ).exists():
            return True
        return _diploma_aprobado_en_meta(waba, nombre)

    return bool(_db_o_nada(_local_o_meta, False))


def phone_id_para_diploma(estudiante) -> str:
    """Línea de la empresa cuando el envío ya no está dentro del chat.

    AgriCapital sale por la línea 3, y otra empresa por su phone id, solo si
    la plantilla del diploma está aprobada en esa cuenta. Si no, vacío: se
    deja la línea del turno, o la línea 1 si no hay turno.
    """
    if estudiante is None:
        return ''
    from core.lineas.registro_abrir import phone_id_linea_registro
    from core.lineas.registro_agricapital import es_cliente_agricapital

    candidato = ''
    cliente_id = getattr(estudiante, 'cliente_id', None)
    if es_cliente_agricapital(cliente_id):
        candidato = phone_id_linea_registro()
    if not candidato:
        candidato = (getattr(getattr(estudiante, 'cliente', None), 'phone_id_meta', '') or '').strip()
    if not candidato and cliente_id:
        try:
            from core.lineas.meta import lineas_producto

            for linea in lineas_producto():
                if linea.cliente_id == cliente_id and (linea.phone_id or '').strip():
                    candidato = linea.phone_id.strip()
                    break
        except Exception:
            logger.exception('phone_id_para_diploma')
    if candidato and _diploma_aprobado_en(candidato):
        return candidato
    return ''


def _phone_id_de_entrega(telefono: str, media_url: str | None) -> str:
    """La línea del turno gana. Si el turno no la fijó, la de la empresa."""
    from core.canal.sandbox_canal import phone_id_salida_explicito

    explicito = phone_id_salida_explicito()
    if explicito:
        return explicito
    _nombre, _curso, _codigo, cert = _datos_certificado(telefono, media_url)
    return phone_id_para_diploma(getattr(cert, 'estudiante', None) if cert else None)


def enviar_diploma_plantilla_meta(
    telefono,
    media_url,
    *,
    nombre_estudiante: str = '',
    curso: str = '',
    codigo: str = '',
) -> dict | None:
    """None si no hay plantilla. El caller sigue con imagen de sesión."""
    nombre = nombre_plantilla_diploma()
    if not nombre or not str(media_url or '').strip():
        return None
    idioma = (getattr(settings, 'META_TEMPLATE_DIPLOMA_IDIOMA', 'es') or 'es').strip() or 'es'
    variables = {
        '1': (nombre_estudiante or 'estudiante')[:1024],
        '2': (curso or 'curso')[:1024],
        '3': (codigo or '')[:1024],
    }
    from core.lineas.sender import sender_de_linea

    sender = sender_de_linea(_phone_id_de_entrega(telefono, media_url) or None)
    if getattr(sender, 'canal', '') == 'meta':
        return sender.plantilla_imagen(
            telefono,
            nombre,
            media_url,
            variables,
            idioma=idioma,
            agente='diploma_meta',
        )

    from core.canal.sandbox_canal import enviar_meta_plantilla_imagen

    return enviar_meta_plantilla_imagen(
        telefono,
        nombre,
        media_url,
        variables,
        idioma=idioma,
        agente_evento='diploma_meta',
    )


def entregar_si_corresponde(
    telefono: str,
    texto: str,
    media_url: str | None = None,
    *,
    agente: str = '',
) -> dict | None:
    """None si no es diploma. Si lo es, plantilla → sesión y alinea el flag."""
    if not es_entrega_diploma(texto, media_url):
        return None

    nombre, curso_nombre, codigo, cert = _datos_certificado(telefono, media_url)
    if cert is not None:
        from core.certificados.nota_antes_diploma import omite_diploma_sin_nota

        if omite_diploma_sin_nota(cert.estudiante, cert.curso):
            logger.info('diploma_omitido_sin_nota cert=%s', cert.pk)
            return {
                'success': False,
                'mensaje_id': None,
                'response': 'sin_nota_cierre',
                'modo': 'sin_nota',
            }
        from core.certificados.nota_antes_diploma import reservar_envio_diploma, soltar_reserva_diploma

        if not reservar_envio_diploma(cert):
            logger.info('diploma_ya_en_camino cert=%s', cert.pk)
            return {
                'success': False,
                'mensaje_id': None,
                'response': 'ya_enviado',
                'modo': 'ya_enviado',
            }
    else:
        soltar_reserva_diploma = None
    try:
        r_tpl = enviar_diploma_plantilla_meta(
            telefono,
            media_url,
            nombre_estudiante=nombre,
            curso=curso_nombre,
            codigo=codigo,
        )
        if r_tpl and r_tpl.get('success'):
            _marcar_enviado(cert, telefono)
            return {**r_tpl, 'modo': 'plantilla_meta'}

        if r_tpl is not None:
            logger.warning('diploma_entrega_plantilla_fallo; se intenta imagen de sesión')

        resultado = _enviar_sesion(telefono, texto, media_url, agente=agente or 'diploma_meta')
        if resultado and resultado.get('success'):
            _marcar_enviado(cert, telefono)
            return {**resultado, 'modo': 'sesion_meta'}
        return resultado or {'success': False, 'mensaje_id': None, 'response': 'diploma_envio_fallo'}
    finally:
        if soltar_reserva_diploma is not None:
            soltar_reserva_diploma(cert)


def _enviar_sesion(telefono: str, texto: str, media_url: str | None, *, agente: str) -> dict:
    from core.lineas.sender import sender_de_linea

    sender = sender_de_linea(_phone_id_de_entrega(telefono, media_url) or None)
    if getattr(sender, 'canal', '') == 'meta':
        return sender.texto(telefono, texto, media_url=media_url, agente=agente)

    from core.canal.sandbox_canal import enviar_meta

    return enviar_meta(
        telefono,
        texto,
        media_url=media_url,
        canal_evento='certificado',
        agente_evento=agente,
    )


def _digitos_telefono(valor: str) -> str:
    return ''.join(c for c in str(valor or '') if c.isdigit())


def _codigo_desde_media(media_url: str | None) -> str:
    m = _CODIGO_EN_URL.search(str(media_url or ''))
    return (m.group(1) if m else '').strip()


def _db_o_nada(fn, default=None):
    """SimpleTestCase sin DB no debe tumbar el envío del diploma."""
    try:
        return fn()
    except Exception as e:
        if e.__class__.__name__ == 'DatabaseOperationForbidden':
            return default
        raise


def _datos_certificado(telefono: str, media_url: str | None):
    """Nombre, curso, código y fila Certificado si se puede resolver sin ambigüedad."""
    codigo_url = _codigo_desde_media(media_url)

    def _buscar():
        from core.models import Estudiante
        from core.certificados.models_certificados import Certificado

        cert = None
        if codigo_url:
            cert = Certificado.objects.filter(codigo_verificacion=codigo_url).first()
        if cert is None:
            digits = _digitos_telefono(telefono)
            if len(digits) >= 10:
                qs = Estudiante.objects.filter(telefono__endswith=digits[-10:])
                n = qs.count()
                if n == 1:
                    cert = (
                        Certificado.objects.filter(estudiante=qs.get())
                        .order_by('-id')
                        .first()
                    )
                elif n != 1:
                    logger.warning('diploma_entrega_tel_ambiguo n=%s', n)
        return cert

    cert = _db_o_nada(_buscar, None)
    if not cert:
        return '', '', codigo_url, None

    est = cert.estudiante
    curso = cert.curso
    return (
        (getattr(est, 'nombre', '') or '')[:1024],
        (getattr(curso, 'nombre', '') or '')[:1024],
        (cert.codigo_verificacion or codigo_url or '')[:1024],
        cert,
    )


def _marcar_enviado(cert, telefono: str) -> None:
    """Alinea admin con el chat. No pisa un envío ya marcado."""

    def _aplicar():
        from core.models import Estudiante
        from core.certificados.models_certificados import Certificado

        objetivo = cert
        if objetivo is None:
            digits = _digitos_telefono(telefono)
            if len(digits) < 10:
                return
            qs = Estudiante.objects.filter(telefono__endswith=digits[-10:])
            if qs.count() != 1:
                return
            objetivo = (
                Certificado.objects.filter(estudiante=qs.get())
                .order_by('-id')
                .first()
            )
        if not objetivo or objetivo.enviado_whatsapp:
            return
        objetivo.enviado_whatsapp = True
        objetivo.fecha_envio = timezone.now()
        objetivo.save(update_fields=['enviado_whatsapp', 'fecha_envio'])

    try:
        _db_o_nada(_aplicar)
    except Exception:
        logger.exception('diploma_entrega_marca_envio')
