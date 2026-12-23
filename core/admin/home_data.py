"""Datos del inicio del admin. Un dict, consultas agregadas, cache 60 s por usuario.

Meta (estado y calidad de la línea) no entra aquí: lo pide un endpoint aparte.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, time, timedelta

from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

logger = logging.getLogger(__name__)

CACHE_TTL = 60
META_LINEA_TTL = 600
META_LINEA_TTL_FALLO = 60

_TOOLTIP_FALLOS = (
    'Envíos fallidos de WhatsApp en 24 h, más eventos de webhook Meta con error. '
    'Las tareas Celery fallidas no entran: no hay historial consultable (Sin dato).'
)

_DIAS = (
    'lunes',
    'martes',
    'miércoles',
    'jueves',
    'viernes',
    'sábado',
    'domingo',
)
_MESES = (
    '',
    'enero',
    'febrero',
    'marzo',
    'abril',
    'mayo',
    'junio',
    'julio',
    'agosto',
    'septiembre',
    'octubre',
    'noviembre',
    'diciembre',
)


def home_para(user, *, force: bool = False) -> dict:
    """Dict del inicio. Cache 60 s por usuario. force=True lo vuelve a calcular."""
    key = _cache_key(user)
    if not force and key:
        try:
            hit = cache.get(key)
        except Exception:
            logger.exception('inicio_cache_lectura')
            hit = None
        if isinstance(hit, dict):
            return hit
    data = construir_inicio(user)
    if key:
        try:
            cache.set(key, data, CACHE_TTL)
        except Exception:
            logger.info('cache inicio no disponible', exc_info=True)
    return data


def invalidar_home(user) -> None:
    key = _cache_key(user)
    if not key:
        return
    try:
        cache.delete(key)
    except Exception:
        logger.info('no se pudo invalidar el cache del inicio', exc_info=True)


def badge_nav(user, clave: str) -> str:
    """Conteo para el menú. Vacío si es 0, para que Unfold no pinte el badge."""
    data = home_para(user)
    try:
        n = int((data.get('badges') or {}).get(clave) or 0)
    except (TypeError, ValueError):
        n = 0
    return str(n) if n else ''


def estado_lineas() -> list[dict]:
    """Estado y calidad en Meta. Nunca lanza. Cache 10 min por línea."""
    try:
        from core.campanas.plantilla_meta_editor import lineas_disponibles
    except Exception:
        logger.info('lineas de whatsapp no disponibles', exc_info=True)
        return []
    salida = []
    for phone_id, nombre in lineas_disponibles():
        salida.append(estado_una_linea(str(phone_id), str(nombre)))
    return salida


def estado_una_linea(phone_id: str, nombre: str) -> dict:
    phone_id = (phone_id or '').strip()
    base = {
        'id': phone_id,
        'nombre': nombre or 'Línea',
        'estado': 'Sin dato',
        'numero': 'Sin dato',
        'calidad': 'Sin dato',
    }
    if not phone_id:
        return base
    key = f'eki-meta-linea-v1-{phone_id}'
    try:
        hit = cache.get(key)
    except Exception:
        logger.exception('inicio_linea_cache_lectura')
        hit = None
    if isinstance(hit, dict) and hit.get('id') == phone_id:
        return hit
    try:
        dato = _graph_linea(phone_id)
    except Exception:
        logger.info('meta linea sin dato phone=%s', phone_id, exc_info=True)
        try:
            cache.set(key, base, META_LINEA_TTL_FALLO)
        except Exception:
            logger.exception('inicio_linea_cache_fallo')
        return base
    dato['id'] = phone_id
    dato['nombre'] = nombre or 'Línea'
    try:
        cache.set(key, dato, META_LINEA_TTL)
    except Exception:
        logger.exception('inicio_linea_cache_guardar')
    return dato


def construir_inicio(user) -> dict:
    ahora = timezone.localtime()
    saludo = _saludo(user, ahora.hour)
    fecha = (
        f'{_DIAS[ahora.weekday()]} {ahora.day} de {_MESES[ahora.month]}'
        f' · actualizado {ahora:%H:%M}'
    )
    vacio = _vacio(saludo, fecha, ahora)
    if user is None or not getattr(user, 'is_authenticated', False):
        return vacio
    try:
        return _armar(user, ahora, saludo, fecha)
    except Exception:
        logger.exception('inicio admin no se pudo armar')
        return vacio


def _armar(user, ahora, saludo: str, fecha: str) -> dict:
    from core.admin.home_data_armar_acciones import armar_acciones_inicio
    from core.admin.home_data_armar_conteos import conteos_operacionales_inicio
    from core.admin.home_data_armar_estudiante import metricas_estudiante_inicio
    from core.admin.home_data_armar_fallos import contar_envios_fallidos_24h
    from core.admin.home_data_armar_respuesta import respuesta_inicio_armada
    from core.admin.home_data_armar_webhook import metricas_webhook_inicio

    puede_est = _puede(user, 'core.view_estudiante')
    puede_cert = _puede(user, 'core.view_certificado')
    puede_wh = _puede(user, 'core.view_metawebhookevento')
    puede_plantilla = _puede(user, 'core.view_plantillameta')
    puede_modulo = _puede(user, 'core.view_modulo')
    puede_log = _puede(user, 'core.view_whatsapplog')

    hace_24 = ahora - timedelta(hours=24)
    hace_5 = ahora - timedelta(minutes=5)
    inicio_mes = timezone.make_aware(
        datetime.combine(ahora.date().replace(day=1), time.min),
        ahora.tzinfo,
    )

    activas, sin_progreso, completaron, avance = metricas_estudiante_inicio(
        puede_est=puede_est,
        inicio_mes=inicio_mes,
    )
    envios_fallidos = contar_envios_fallidos_24h(puede_log=puede_log, hace_24=hace_24)
    errores_24, sin_respuesta, sin_respuesta_24, errores = metricas_webhook_inicio(
        puede_wh=puede_wh,
        hace_24=hace_24,
        hace_5=hace_5,
    )
    certs, plantillas, borradores = conteos_operacionales_inicio(
        puede_cert=puede_cert,
        puede_plantilla=puede_plantilla,
        puede_modulo=puede_modulo,
    )

    mensajes = _mensajes_14_dias() if puede_log else _serie_vacia(ahora)
    if puede_log:
        from core.admin.home_data_armar_webhook import sumar_fallos_entrega

        errores = sumar_fallos_entrega(errores)
    lineas = _lineas_locales(
        mensajes_hoy=mensajes['hoy'] if puede_log else None,
        sin_respuesta_24=sin_respuesta_24 if puede_wh else None,
        puede_log=puede_log,
        puede_wh=puede_wh,
        por_linea=mensajes.get('por_linea') or {},
        fallos_por_linea=mensajes.get('fallos_por_linea') or {},
        sin_linea_hoy=int(mensajes.get('sin_linea_hoy') or 0),
        fallos_hoy=mensajes.get('fallos_hoy'),
    )
    acciones = armar_acciones_inicio(
        puede_cert=puede_cert,
        certs=certs,
        puede_est=puede_est,
        sin_progreso=sin_progreso,
        puede_wh=puede_wh,
        sin_respuesta=sin_respuesta,
        puede_plantilla=puede_plantilla,
        plantillas=plantillas,
        puede_modulo=puede_modulo,
        borradores=borradores,
    )
    return respuesta_inicio_armada(
        saludo=saludo,
        fecha=fecha,
        ahora=ahora,
        twilio_mes=_twilio_mes(),
        tooltip_fallos=_TOOLTIP_FALLOS,
        activas=activas,
        avance=avance,
        completaron=completaron,
        envios_fallidos=envios_fallidos,
        errores_24=errores_24,
        acciones=acciones,
        lineas=lineas,
        mensajes=mensajes,
        errores=errores,
        plantillas=plantillas,
        borradores=borradores,
        puede_plantilla=puede_plantilla,
        puede_modulo=puede_modulo,
    )


def _lineas_locales(
    *,
    mensajes_hoy,
    sin_respuesta_24,
    puede_log: bool,
    puede_wh: bool,
    por_linea: dict | None = None,
    fallos_por_linea: dict | None = None,
    sin_linea_hoy: int = 0,
    fallos_hoy=None,
) -> list[dict]:
    try:
        from core.campanas.plantilla_meta_editor import lineas_disponibles

        configuradas = list(lineas_disponibles())
    except Exception:
        logger.info('no se leyeron las lineas configuradas', exc_info=True)
        configuradas = []
    una = len(configuradas) == 1
    mapa = por_linea or {}
    fallos_mapa = fallos_por_linea or {}
    filas = []
    for phone_id, nombre in configuradas:
        if not puede_log:
            mensajes = None
            fallos = None
        elif una:
            mensajes = mensajes_hoy
            fallos = fallos_hoy
        else:
            mensajes = int(mapa.get(phone_id, 0))
            fallos = int(fallos_mapa.get(phone_id, 0))
        filas.append({
            'id': phone_id,
            'nombre': nombre,
            'mensajes_hoy': mensajes,
            'sin_respuesta_24h': sin_respuesta_24 if una and puede_wh else None,
            'fallos_hoy': fallos,
            'sin_linea': int(sin_linea_hoy or 0) if puede_log and not una else 0,
        })
    return filas


def _mensajes_14_dias() -> dict:
    from django.db.models import Q
    from django.db.models.functions import TruncDate

    from core.lineas.meta import lineas_producto
    from core.models import WhatsappLog

    ahora = timezone.localtime()
    hoy = ahora.date()
    desde = hoy - timedelta(days=13)
    inicio = timezone.make_aware(datetime.combine(desde, time.min), ahora.tzinfo)
    fallo = (
        Q(estado__iexact='failed')
        | Q(estado__iexact='undelivered')
        | Q(estado__iexact='error')
        | (Q(error_codigo__isnull=False) & ~Q(error_codigo=''))
    )
    filas = (
        WhatsappLog.objects.filter(canal='meta', fecha__gte=inicio)
        .annotate(dia=TruncDate('fecha'))
        .values('dia', 'phone_id')
        .annotate(
            n=Count('id'),
            fallos=Count('id', filter=Q(tipo='SENT') & fallo),
        )
    )
    por_dia = {}
    por_dia_linea = {}
    for fila in filas:
        dia = fila['dia']
        if hasattr(dia, 'date'):
            dia = dia.date()
        phone = (fila.get('phone_id') or '').strip()
        n = int(fila['n'] or 0)
        por_dia[dia] = por_dia.get(dia, 0) + n
        por_dia_linea[(dia, phone)] = {
            'n': n,
            'fallos': int(fila['fallos'] or 0),
        }
    nombres = [(linea.phone_id, linea.nombre) for linea in lineas_producto() if linea.phone_id]
    varias = len(nombres) > 1
    labels = []
    dias = []
    for i in range(13, -1, -1):
        dia = hoy - timedelta(days=i)
        labels.append(dia.strftime('%d/%m'))
        dias.append(dia)
    colores = (
        'var(--color-primary-700)',
        'var(--color-primary-500)',
        'var(--color-primary-300)',
        'var(--color-base-400)',
    )
    datasets = []
    if varias:
        for indice, (phone, nombre) in enumerate(nombres):
            datasets.append({
                'label': nombre,
                'data': [por_dia_linea.get((dia, phone), {}).get('n', 0) for dia in dias],
                'backgroundColor': colores[indice % len(colores)],
                'borderWidth': 0,
            })
        sin_linea_serie = [por_dia_linea.get((dia, ''), {}).get('n', 0) for dia in dias]
        if any(sin_linea_serie):
            datasets.append({
                'label': 'Sin línea',
                'data': sin_linea_serie,
                'backgroundColor': colores[-1],
                'borderWidth': 0,
            })
        nota = 'Cada barra es una línea. Sin línea agrupa mensajes sin phone_id.' if any(sin_linea_serie) else ''
    else:
        datasets.append({
            'label': 'Meta',
            'data': [por_dia.get(dia, 0) for dia in dias],
            'backgroundColor': 'var(--color-primary-500)',
            'borderColor': 'var(--color-primary-600)',
            'borderWidth': 0,
        })
        nota = ''
    import json

    chart_data = json.dumps({
        'labels': labels,
        'datasets': datasets,
    })
    chart_options = json.dumps({
        'scales': {
            'x': {'stacked': True},
            'y': {'stacked': True, 'beginAtZero': True},
        },
        'plugins': {'legend': {'display': True}},
    })
    por_linea = {}
    fallos_por_linea = {}
    sin_linea_hoy = 0
    fallos_hoy = 0
    for (dia, phone), cuenta in por_dia_linea.items():
        if dia != hoy:
            continue
        fallos_hoy += cuenta['fallos']
        if not phone:
            sin_linea_hoy += cuenta['n']
            continue
        por_linea[phone] = por_linea.get(phone, 0) + cuenta['n']
        fallos_por_linea[phone] = fallos_por_linea.get(phone, 0) + cuenta['fallos']
    return {
        'hoy': por_dia.get(hoy, 0),
        'por_linea': por_linea,
        'fallos_por_linea': fallos_por_linea,
        'sin_linea_hoy': sin_linea_hoy,
        'fallos_hoy': fallos_hoy,
        'chart_data': chart_data,
        'chart_options': chart_options,
        'nota': nota,
    }


def _serie_vacia(ahora) -> dict:
    import json

    hoy = ahora.date()
    labels = [(hoy - timedelta(days=i)).strftime('%d/%m') for i in range(13, -1, -1)]
    return {
        'hoy': None,
        'chart_data': json.dumps({
            'labels': labels,
            'datasets': [{
                'label': 'Meta',
                'data': [0] * 14,
                'backgroundColor': 'var(--color-primary-500)',
            }],
        }),
        'chart_options': '{}',
        'nota': '',
        'por_linea': {},
        'fallos_por_linea': {},
        'sin_linea_hoy': 0,
        'fallos_hoy': None,
    }


def _graph_linea(phone_id: str) -> dict:
    import requests

    from core.canal.meta_waba import _headers, _version

    headers = _headers()
    if not headers:
        raise RuntimeError('sin token de Meta')
    url = f'https://graph.facebook.com/{_version()}/{phone_id}'
    resp = requests.get(
        url,
        params={'fields': 'display_phone_number,quality_rating,status'},
        headers=headers,
        timeout=3,
    )
    resp.raise_for_status()
    payload = resp.json()
    if not isinstance(payload, dict) or payload.get('error'):
        raise RuntimeError('graph sin dato')
    status = str(payload.get('status') or '').strip().upper()
    if status == 'CONNECTED':
        estado = 'Conectada'
    elif status:
        estado = 'Con problema'
    else:
        estado = 'Sin dato'
    numero = _ocultar_ultimos(str(payload.get('display_phone_number') or ''))
    return {
        'estado': estado,
        'numero': numero or 'Sin dato',
        'calidad': _calidad(payload.get('quality_rating')),
    }


def _calidad(raw) -> str:
    return {
        'GREEN': 'Alta',
        'YELLOW': 'Media',
        'RED': 'Baja',
    }.get(str(raw or '').strip().upper(), 'Sin dato')


def _ocultar_ultimos(numero: str) -> str:
    numero = (numero or '').strip()
    if not numero:
        return ''
    chars = list(numero)
    vistos = 0
    for i in range(len(chars) - 1, -1, -1):
        if chars[i].isdigit():
            chars[i] = '·'
            vistos += 1
            if vistos == 4:
                break
    return ''.join(chars)


def _twilio_mes() -> str:
    try:
        from core.canal.twilio_balance import twilio_balance_badge

        texto, _tono = twilio_balance_badge()
    except Exception:
        return 'Sin dato'
    match = re.search(r'(\$[0-9]+(?:[.,][0-9]+)?)\s+este mes', texto or '')
    if not match:
        return 'Sin dato'
    return match.group(1)


def _saludo(user, hour: int) -> str:
    from core.templatetags.eki_admin import saludo_por_hora

    nombre = 'equipo'
    if user is not None and getattr(user, 'is_authenticated', False):
        nombre = (
            (getattr(user, 'first_name', '') or '').strip()
            or (user.get_username() or '').strip()
            or 'equipo'
        )
    return saludo_por_hora(nombre, hour)


def _puede(user, perm: str) -> bool:
    if getattr(user, 'is_superuser', False):
        return True
    try:
        return bool(user.has_perm(perm))
    except Exception:
        return False


def _cache_key(user) -> str:
    pk = getattr(user, 'pk', None)
    if not pk:
        return ''
    return f'eki-admin-home-v1-{pk}'


def _vacio(saludo: str, fecha: str, ahora) -> dict:
    serie = _serie_vacia(ahora)
    return {
        'saludo': saludo,
        'fecha_linea': fecha,
        'actualizado': ahora.strftime('%H:%M'),
        'twilio_mes': 'Sin dato',
        'cifras': [
            {'clave': 'activas', 'label': 'Personas activas', 'valor': '0'},
            {'clave': 'avance', 'label': 'Avance promedio', 'valor': '0%'},
            {'clave': 'completaron', 'label': 'Completaron este mes', 'valor': '0'},
            {
                'clave': 'fallos',
                'label': 'Fallos en 24 h',
                'valor': '0',
                'tooltip': _TOOLTIP_FALLOS,
            },
        ],
        'acciones': [],
        'frase': 'Las líneas están al día.',
        'lineas': [],
        'chart_data': serie['chart_data'],
        'chart_options': serie['chart_options'],
        'mensajes_nota': '',
        'errores': [],
        'errores_tabla': {'headers': ['Hora', 'Qué pasó', 'Teléfono', 'Línea'], 'rows': []},
        'errores_url': '/admin/core/whatsapplog/?codigo_twilio=fallos',
        'badges': {'plantillas': 0, 'modulos': 0},
    }
