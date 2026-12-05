"""Bloques campañas, educación, plantillas, gamificación, soporte y certificados (R6)."""
from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate

from core.analitica.dashboard_avanzado_scopes import DashboardMetricasScopes
from core.gamificacion import BadgeEstudiante
from core.models import (
    Badge,
    Campana,
    Certificado,
    Curso,
    EnvioLog,
    ModuloCompletado,
    PerfilGamificacion,
    Plantilla,
    SolicitudSoporte,
    TransaccionPuntos,
)


def metricas_dashboard_operaciones(scopes: DashboardMetricasScopes) -> dict:
    cliente_filtro = scopes.cliente_filtro
    ahora_tz = scopes.ahora_tz
    progresos_q = scopes.progresos_q
    whatsapp_q = scopes.whatsapp_q
    hace_30_dias = scopes.hace_30_dias

    # ========== 4. MÉTRICAS DE CAMPAÑAS ==========
    campanas_q = Campana.objects.filter(cliente_id=cliente_filtro) if cliente_filtro else Campana.objects.all()
    total_campanas = campanas_q.count()
    campanas_ejecutadas = campanas_q.filter(ejecutada=True).count()
    campanas_programadas = campanas_q.filter(fecha_programada__gte=ahora_tz).count()

    from core.domains.analytics.metricas import q_enviolog_fail, q_enviolog_ok

    envios_q = EnvioLog.objects.all()
    if cliente_filtro:
        envios_q = envios_q.filter(campana__cliente_id=cliente_filtro)
    total_envios_campanas = envios_q.count()
    envios_exitosos = envios_q.filter(q_enviolog_ok()).count()
    envios_fallidos = envios_q.filter(q_enviolog_fail()).count()

    tasa_exito_campanas = (envios_exitosos / total_envios_campanas * 100) if total_envios_campanas > 0 else 0

    # ========== 5. MÉTRICAS EDUCATIVAS ==========
    cursos_q = Curso.objects.filter(cliente_id=cliente_filtro) if cliente_filtro else Curso.objects.all()
    total_cursos = cursos_q.count()
    cursos_activos = cursos_q.filter(activo=True).count()

    estudiantes_inscritos = progresos_q.count()
    cursos_completados = progresos_q.filter(completado=True).count()
    cursos_en_proceso = progresos_q.filter(completado=False).count()
    modulos_completados = ModuloCompletado.objects.filter(progreso__in=progresos_q).count()
    corte_stale = ahora_tz - timedelta(days=14)
    estudiantes_iniciaron_y_abandonaron = (
        progresos_q.filter(completado=False)
        .annotate(_mc=Count('modulos_completados'))
        .filter(_mc__gte=1)
        .filter(
            Q(fecha_ultimo_avance__lt=ahora_tz - timedelta(days=7))
            | Q(fecha_ultimo_avance__isnull=True, fecha_inicio__lt=corte_stale)
        )
        .select_related('estudiante', 'curso', 'modulo_actual')
        .order_by(F('fecha_ultimo_avance').asc(nulls_first=True))[:60]
    )

    tasa_completacion = (cursos_completados / estudiantes_inscritos * 100) if estudiantes_inscritos > 0 else 0

    progreso_cursos = []
    for curso in cursos_q[:10]:
        inscritos = progresos_q.filter(curso=curso).count()
        completados = progresos_q.filter(curso=curso, completado=True).count()
        porcentaje = (completados / inscritos * 100) if inscritos > 0 else 0

        progreso_cursos.append({
            'curso': curso,
            'inscritos': inscritos,
            'completados': completados,
            'porcentaje': round(porcentaje, 1)
        })

    # ========== 6. MÉTRICAS DE PLANTILLAS ==========
    total_plantillas = Plantilla.objects.count()
    plantillas_activas = Plantilla.objects.filter(activa=True).count()
    plantillas_twilio = Plantilla.objects.filter(twilio_template_sid__isnull=False, aprobada_twilio=True).count()
    top_plantillas = Plantilla.objects.filter(activa=True).order_by('-veces_usada')[:8]

    # ========== 7. MÉTRICAS DE GAMIFICACIÓN ==========
    total_puntos_otorgados = TransaccionPuntos.objects.filter(tipo='credito').aggregate(total=Sum('puntos'))['total'] or 0
    total_puntos_canjeados = TransaccionPuntos.objects.filter(tipo='debito').aggregate(total=Sum('puntos'))['total'] or 0
    total_badges = Badge.objects.count()
    badges_otorgados = BadgeEstudiante.objects.count()
    perfiles_gamificacion = PerfilGamificacion.objects.count()

    # ========== 8. MÉTRICAS DE SOPORTE ==========
    solicitudes_q = SolicitudSoporte.objects.filter(estudiante__cliente_id=cliente_filtro) if cliente_filtro else SolicitudSoporte.objects.all()
    total_solicitudes = solicitudes_q.count()
    solicitudes_pendientes = solicitudes_q.filter(estado='pendiente').count()
    solicitudes_atendiendo = solicitudes_q.filter(estado='en_atencion').count()
    solicitudes_resueltas = solicitudes_q.filter(estado='resuelta').count()

    # ========== 9. MÉTRICAS DE CERTIFICADOS ==========
    certs_q = Certificado.objects.filter(estudiante__cliente_id=cliente_filtro) if cliente_filtro else Certificado.objects.all()
    total_certificados = certs_q.count()
    certificados_generados_30d = certs_q.filter(fecha_emision__gte=hace_30_dias).count()

    # ========== 10. ANÁLISIS TEMPORAL ==========
    mensajes_por_dia = whatsapp_q.filter(fecha__gte=hace_30_dias).annotate(
        dia=TruncDate('fecha')
    ).values('dia').annotate(
        total=Count('id'),
        enviados=Count('id', filter=Q(tipo='SENT')),
        recibidos=Count('id', filter=Q(tipo='INCOMING'))
    ).order_by('dia')

    fechas = []
    mensajes_diarios = []
    envios_diarios = []

    for item in mensajes_por_dia:
        fechas.append(item['dia'].strftime('%d/%m'))
        mensajes_diarios.append(item['total'])
        envios_diarios.append(item['enviados'])

    return {
        'total_campanas': total_campanas,
        'campanas_ejecutadas': campanas_ejecutadas,
        'campanas_programadas': campanas_programadas,
        'total_envios_campanas': total_envios_campanas,
        'envios_exitosos': envios_exitosos,
        'envios_fallidos': envios_fallidos,
        'tasa_exito_campanas': tasa_exito_campanas,
        'total_cursos': total_cursos,
        'cursos_activos': cursos_activos,
        'estudiantes_inscritos': estudiantes_inscritos,
        'cursos_completados': cursos_completados,
        'cursos_en_proceso': cursos_en_proceso,
        'modulos_completados': modulos_completados,
        'estudiantes_iniciaron_y_abandonaron': estudiantes_iniciaron_y_abandonaron,
        'tasa_completacion': tasa_completacion,
        'progreso_cursos': progreso_cursos,
        'total_plantillas': total_plantillas,
        'plantillas_activas': plantillas_activas,
        'plantillas_twilio': plantillas_twilio,
        'top_plantillas': top_plantillas,
        'total_puntos_otorgados': total_puntos_otorgados,
        'total_puntos_canjeados': total_puntos_canjeados,
        'total_badges': total_badges,
        'badges_otorgados': badges_otorgados,
        'perfiles_gamificacion': perfiles_gamificacion,
        'total_solicitudes': total_solicitudes,
        'solicitudes_pendientes': solicitudes_pendientes,
        'solicitudes_atendiendo': solicitudes_atendiendo,
        'solicitudes_resueltas': solicitudes_resueltas,
        'total_certificados': total_certificados,
        'certificados_generados_30d': certificados_generados_30d,
        'fechas': fechas,
        'mensajes_diarios': mensajes_diarios,
        'envios_diarios': envios_diarios,
    }


def alertas_y_kpis_dashboard_metricas(clientes: dict, mensajeria: dict, operaciones: dict) -> dict:
    mensajes_error = mensajeria['mensajes_error']
    solicitudes_pendientes = operaciones['solicitudes_pendientes']
    estudiantes_nuevos_7d = clientes['estudiantes_nuevos_7d']
    total_clientes = clientes['total_clientes']
    clientes_activos = clientes['clientes_activos']
    tasa_exito_campanas = operaciones['tasa_exito_campanas']
    estudiantes_activos = clientes['estudiantes_activos']
    mensajes_7d = mensajeria['mensajes_7d']
    mensajes_24h = mensajeria['mensajes_24h']

    alertas = []

    if mensajes_error > 10:
        alertas.append({
            'tipo': 'error',
            'titulo': 'Altos errores de envío',
            'mensaje': f'{mensajes_error} mensajes con error en las últimas 24h',
            'icono': '⚠️'
        })

    if solicitudes_pendientes > 5:
        alertas.append({
            'tipo': 'warning',
            'titulo': 'Solicitudes de soporte pendientes',
            'mensaje': f'{solicitudes_pendientes} solicitudes esperando atención',
            'icono': '📞'
        })

    if estudiantes_nuevos_7d == 0:
        alertas.append({
            'tipo': 'info',
            'titulo': 'Sin nuevos estudiantes',
            'mensaje': 'No se registraron estudiantes en los últimos 7 días',
            'icono': '📈'
        })

    kpis = [
        {
            'titulo': 'Total Clientes',
            'valor': f"{total_clientes}",
            'cambio': f"{clientes_activos} activos",
            'tendencia': 'up',
            'icono': '🏢',
            'color': 'info'
        },
        {
            'titulo': 'Tasa de Éxito',
            'valor': f"{tasa_exito_campanas:.1f}%",
            'cambio': '+2.3%',
            'tendencia': 'up',
            'icono': '🎯',
            'color': 'primary'
        },
        {
            'titulo': 'Estudiantes Activos',
            'valor': f"{estudiantes_activos:,}",
            'cambio': f"+{estudiantes_nuevos_7d}",
            'tendencia': 'up',
            'icono': '👥',
            'color': 'info'
        },
        {
            'titulo': 'Mensajes Enviados',
            'valor': f"{mensajes_7d:,}",
            'cambio': f"+{mensajes_24h}",
            'tendencia': 'up',
            'icono': '💬',
            'color': 'warning'
        }
    ]

    return {'alertas': alertas, 'kpis': kpis}