"""Bloques mensajería y GEI del dashboard métricas (extracto R6)."""
import re
from datetime import timedelta

from django.db.models import Max, Q

from core.analitica.dashboard_avanzado_scopes import DashboardMetricasScopes
from core.models import Estudiante

try:
    from core.puentes import FichaGEI, SesionFormulario
except ImportError:
    FichaGEI = None
    SesionFormulario = None


def metricas_dashboard_mensajeria(scopes: DashboardMetricasScopes) -> dict:
    estudiantes_q = scopes.estudiantes_q
    whatsapp_q = scopes.whatsapp_q
    hace_1_dia = scopes.hace_1_dia
    hace_7_dias = scopes.hace_7_dias
    hace_30_dias = scopes.hace_30_dias

    total_mensajes = whatsapp_q.count()
    mensajes_24h = whatsapp_q.filter(fecha__gte=hace_1_dia).count()
    mensajes_7d = whatsapp_q.filter(fecha__gte=hace_7_dias).count()
    mensajes_30d = whatsapp_q.filter(fecha__gte=hace_30_dias).count()

    mensajes_enviados = whatsapp_q.filter(tipo='SENT').count()
    mensajes_recibidos = whatsapp_q.filter(tipo='INCOMING').count()
    mensajes_error = whatsapp_q.filter(
        tipo='SENT',
    ).filter(
        Q(estado__iexact='error') | Q(estado__iexact='failed') | Q(estado__iexact='undelivered')
    ).count()
    mensajes_recibidos_confirmados = whatsapp_q.filter(
        tipo='SENT',
        estado__in=['SENT', 'DELIVERED', 'READ', 'sent', 'delivered', 'read'],
    ).count()
    mensajes_abiertos = whatsapp_q.filter(
        tipo='SENT', estado__iexact='READ'
    ).count()
    mensajes_entregados = whatsapp_q.filter(
        tipo='SENT', estado__iexact='DELIVERED'
    ).count()
    mensajes_en_transito = whatsapp_q.filter(
        tipo='SENT',
        estado__in=['PENDING', 'QUEUED', 'SENDING', 'pending', 'queued', 'sending'],
    ).count()

    estudiantes_abrieron = Estudiante.objects.filter(
        telefono__in=whatsapp_q.filter(tipo='SENT', estado__iexact='READ').values_list('telefono', flat=True)
    ).values('id', 'nombre', 'telefono').order_by('nombre')[:50]

    aperturas_rows = (
        whatsapp_q.filter(tipo='SENT', estado__iexact='READ')
        .values('telefono')
        .annotate(ultima=Max('fecha'))
        .order_by('-ultima')[:50]
    )
    tel_a_nombre = {}
    for est in estudiantes_q.filter(activo=True).only('nombre', 'telefono'):
        digits = re.sub(r'\D', '', est.telefono or '')
        if len(digits) >= 8:
            tel_a_nombre[digits] = est.nombre
            tel_a_nombre[digits[-10:]] = est.nombre
    aperturas_whatsapp = []
    for row in aperturas_rows:
        tel = row['telefono'] or ''
        d = re.sub(r'\D', '', tel)
        nombre = ''
        if len(d) >= 8:
            nombre = tel_a_nombre.get(d) or tel_a_nombre.get(d[-10:]) or ''
        aperturas_whatsapp.append(
            {'telefono': tel, 'nombre': nombre or '—', 'fecha': row['ultima']}
        )

    bot_comercial_sent = whatsapp_q.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL'
    ).count()
    bot_comercial_read = whatsapp_q.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', estado__iexact='READ'
    ).count()
    bot_comercial_delivered = whatsapp_q.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', estado__iexact='DELIVERED'
    ).count()

    tasa_exito_mensajes = ((mensajes_enviados - mensajes_error) / mensajes_enviados * 100) if mensajes_enviados > 0 else 0

    return {
        'total_mensajes': total_mensajes,
        'mensajes_24h': mensajes_24h,
        'mensajes_7d': mensajes_7d,
        'mensajes_30d': mensajes_30d,
        'mensajes_enviados': mensajes_enviados,
        'mensajes_recibidos': mensajes_recibidos,
        'mensajes_error': mensajes_error,
        'mensajes_recibidos_confirmados': mensajes_recibidos_confirmados,
        'mensajes_entregados': mensajes_entregados,
        'mensajes_abiertos': mensajes_abiertos,
        'mensajes_en_transito': mensajes_en_transito,
        'estudiantes_abrieron': estudiantes_abrieron,
        'aperturas_whatsapp': aperturas_whatsapp,
        'bot_comercial_sent': bot_comercial_sent,
        'bot_comercial_read': bot_comercial_read,
        'bot_comercial_delivered': bot_comercial_delivered,
        'tasa_exito_mensajes': tasa_exito_mensajes,
    }


def metricas_dashboard_gei(scopes: DashboardMetricasScopes) -> dict:
    cliente_filtro = scopes.cliente_filtro
    ahora_tz = scopes.ahora_tz

    gei_disponible = FichaGEI is not None and SesionFormulario is not None
    gei_fichas_total = gei_fichas_30d = 0
    gei_sesiones_activas = gei_sesiones_completadas_30d = 0
    gei_promedio_completitud = 0.0
    gei_fichas_completas = gei_fichas_parciales = gei_fichas_pendientes = 0
    gei_campo_menor = None
    gei_tiempo_promedio_min = None
    if gei_disponible:
        try:
            from core.puentes import CAMPOS_GEI_7
        except Exception:
            CAMPOS_GEI_7 = ()
        fichas_gei_q = FichaGEI.objects.all()
        ses_gei_q = SesionFormulario.objects.all()
        if cliente_filtro:
            fichas_gei_q = fichas_gei_q.filter(cliente_id=cliente_filtro)
            ses_gei_q = ses_gei_q.filter(estudiante__cliente_id=cliente_filtro)
        gei_fichas_total = fichas_gei_q.count()
        gei_fichas_30d = fichas_gei_q.filter(fecha_inicio__gte=ahora_tz - timedelta(days=30)).count()
        gei_sesiones_activas = ses_gei_q.filter(completado=False).count()
        gei_sesiones_completadas_30d = ses_gei_q.filter(
            completado=True, fecha_update__gte=ahora_tz - timedelta(days=30)
        ).count()
        _muestra = list(fichas_gei_q.order_by("-fecha_update")[:300])
        nulos_por_campo = {c: 0 for c in CAMPOS_GEI_7}
        if _muestra:
            suma_pct = 0
            for ficha in _muestra:
                pct = int(ficha.completitud_pct or 0)
                suma_pct += pct
                if pct == 100:
                    gei_fichas_completas += 1
                elif pct == 0:
                    gei_fichas_pendientes += 1
                else:
                    gei_fichas_parciales += 1
                for c in CAMPOS_GEI_7:
                    v = getattr(ficha, c, None)
                    if v is None or v == "":
                        nulos_por_campo[c] += 1
            gei_promedio_completitud = suma_pct / len(_muestra)
            if nulos_por_campo:
                cm = max(nulos_por_campo.items(), key=lambda kv: kv[1])
                if cm[1] > 0:
                    gei_campo_menor = {
                        "campo": cm[0],
                        "fichas_sin_dato": cm[1],
                        "porcentaje_sin_dato": round(cm[1] * 100 / len(_muestra), 1),
                    }

        completadas_30d_qs = list(
            ses_gei_q.filter(
                completado=True, fecha_update__gte=ahora_tz - timedelta(days=30)
            )[:300]
        )
        if completadas_30d_qs:
            total_seg = 0
            n_sesiones = 0
            for s in completadas_30d_qs:
                if s.fecha_inicio and s.fecha_update:
                    total_seg += (s.fecha_update - s.fecha_inicio).total_seconds()
                    n_sesiones += 1
            if n_sesiones:
                gei_tiempo_promedio_min = round((total_seg / n_sesiones) / 60, 1)

    return {
        'gei_disponible': gei_disponible,
        'gei_fichas_total': gei_fichas_total,
        'gei_fichas_30d': gei_fichas_30d,
        'gei_sesiones_activas': gei_sesiones_activas,
        'gei_sesiones_completadas_30d': gei_sesiones_completadas_30d,
        'gei_promedio_completitud': gei_promedio_completitud,
        'gei_fichas_completas': gei_fichas_completas,
        'gei_fichas_parciales': gei_fichas_parciales,
        'gei_fichas_pendientes': gei_fichas_pendientes,
        'gei_campo_menor': gei_campo_menor,
        'gei_tiempo_promedio_min': gei_tiempo_promedio_min,
    }