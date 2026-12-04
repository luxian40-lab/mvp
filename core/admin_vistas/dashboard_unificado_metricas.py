"""Agregados KPI y querysets filtrados del dashboard unificado."""
import logging

from django.db.models import Avg, Count, Q

from core.models import Cliente, Curso, Estudiante, ModuloCompletado, ProgresoEstudiante, WhatsappLog

logger = logging.getLogger(__name__)


def _dashboard_metricas_filtradas(
    *,
    cliente_id,
    curso_id,
    fecha_inicio_dt,
    fecha_fin_dt,
    grupo_id,
    para_embudo,
    incluir_detalle,
    cursos_selector_analitica,
    charts_y_nps_pulso,
):
    """
    Querysets acotados + totales ejecutivos/learning.
    Devuelve dict con métricas, querysets y series del pulso.
    """
    cursos_all = cursos_selector_analitica(cliente_id=cliente_id, para_embudo=para_embudo)
    if curso_id and not cursos_all.filter(pk=curso_id).exists():
        curso_id = None

    estudiantes_q = Estudiante.objects.filter(activo=True)
    if cliente_id:
        estudiantes_q = estudiantes_q.filter(cliente_id=cliente_id)
    if curso_id:
        estudiantes_q = estudiantes_q.filter(progresos__curso_id=curso_id).distinct()
    if fecha_inicio_dt:
        estudiantes_q = estudiantes_q.filter(fecha_registro__date__gte=fecha_inicio_dt)
    if fecha_fin_dt:
        estudiantes_q = estudiantes_q.filter(fecha_registro__date__lte=fecha_fin_dt)
    if grupo_id:
        estudiantes_q = estudiantes_q.filter(grupos__id=grupo_id).distinct()

    progreso_q = ProgresoEstudiante.objects.select_related('estudiante', 'curso')
    if cliente_id:
        progreso_q = progreso_q.filter(estudiante__cliente_id=cliente_id)
    if curso_id:
        progreso_q = progreso_q.filter(curso_id=curso_id)
    if fecha_inicio_dt:
        progreso_q = progreso_q.filter(fecha_inicio__date__gte=fecha_inicio_dt)
    if fecha_fin_dt:
        progreso_q = progreso_q.filter(fecha_inicio__date__lte=fecha_fin_dt)
    if grupo_id:
        progreso_q = progreso_q.filter(estudiante__grupos__id=grupo_id).distinct()

    modulos_completados_q = ModuloCompletado.objects.select_related('progreso', 'modulo')
    if cliente_id:
        modulos_completados_q = modulos_completados_q.filter(progreso__estudiante__cliente_id=cliente_id)
    if curso_id:
        modulos_completados_q = modulos_completados_q.filter(progreso__curso_id=curso_id)
    if fecha_inicio_dt:
        modulos_completados_q = modulos_completados_q.filter(fecha_completado__date__gte=fecha_inicio_dt)
    if fecha_fin_dt:
        modulos_completados_q = modulos_completados_q.filter(fecha_completado__date__lte=fecha_fin_dt)
    if grupo_id:
        modulos_completados_q = modulos_completados_q.filter(
            progreso__estudiante__grupos__id=grupo_id
        ).distinct()

    whatsapp_q = WhatsappLog.objects.all()
    if fecha_inicio_dt:
        whatsapp_q = whatsapp_q.filter(fecha__date__gte=fecha_inicio_dt)
    if fecha_fin_dt:
        whatsapp_q = whatsapp_q.filter(fecha__date__lte=fecha_fin_dt)

    if cliente_id or curso_id:
        estudiantes_scope = Estudiante.objects.filter(activo=True)
        if cliente_id:
            estudiantes_scope = estudiantes_scope.filter(cliente_id=cliente_id)
        if curso_id:
            estudiantes_scope = estudiantes_scope.filter(progresos__curso_id=curso_id).distinct()
        if grupo_id:
            estudiantes_scope = estudiantes_scope.filter(grupos__id=grupo_id).distinct()

        telefonos_scope = estudiantes_scope.exclude(telefono='').values_list('telefono', flat=True)
        whatsapp_q = whatsapp_q.filter(
            Q(estudiante__in=estudiantes_scope) | Q(telefono__in=telefonos_scope)
        ).distinct()

    total_estudiantes = estudiantes_q.count()

    if cliente_id:
        total_clientes = Cliente.objects.filter(id=cliente_id).count()
    elif curso_id or fecha_inicio_dt or fecha_fin_dt:
        total_clientes = Cliente.objects.filter(estudiantes__in=estudiantes_q).distinct().count()
    else:
        total_clientes = Cliente.objects.count()

    progreso_filter_q = Q(progresoestudiante__id__in=progreso_q.values('id'))
    progreso_por_curso_qs = Curso.objects.all()
    if cliente_id or curso_id or fecha_inicio_dt or fecha_fin_dt:
        progreso_por_curso_qs = progreso_por_curso_qs.filter(progreso_filter_q)

    progreso_por_curso = progreso_por_curso_qs.annotate(
        total_estudiantes=Count('progresoestudiante', filter=progreso_filter_q, distinct=True),
        total_modulos_completados=Count('progresoestudiante__modulos_completados', filter=progreso_filter_q, distinct=True),
        completados=Count(
            'progresoestudiante',
            filter=progreso_filter_q & Q(progresoestudiante__completado=True),
            distinct=True,
        ),
    ).order_by('nombre')

    total_cursos = Curso.objects.count() if not (cliente_id or curso_id or fecha_inicio_dt or fecha_fin_dt) else progreso_por_curso.count()

    total_mensajes_whatsapp = whatsapp_q.count()
    mensajes_enviados = whatsapp_q.filter(tipo='SENT').count()
    mensajes_recibidos = whatsapp_q.filter(tipo='INCOMING').count()
    total_audios = whatsapp_q.filter(es_audio=True).count()
    total_agentes_ia = whatsapp_q.filter(agente_usado__isnull=False).exclude(agente_usado='').count()

    wa_entregados = whatsapp_q.filter(tipo='SENT', estado__iexact='DELIVERED').count()
    wa_leidos = whatsapp_q.filter(tipo='SENT', estado__iexact='READ').count()
    wa_en_transito = whatsapp_q.filter(
        tipo='SENT',
        estado__in=['PENDING', 'QUEUED', 'SENDING', 'pending', 'queued', 'sending'],
    ).count()
    wa_bot_comercial_sent = whatsapp_q.filter(tipo='SENT', agente_usado='BOT_COMERCIAL').count()
    wa_bot_comercial_read = whatsapp_q.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', estado__iexact='READ'
    ).count()

    total_progreso = progreso_q.count()
    total_modulos_completados = modulos_completados_q.count()
    cursos_completados = progreso_q.filter(completado=True).count()

    try:
        from core.certificados.models_certificados import Certificado

        certificados_q = Certificado.objects.all()
        if cliente_id:
            certificados_q = certificados_q.filter(estudiante__cliente_id=cliente_id)
        if curso_id:
            certificados_q = certificados_q.filter(curso_id=curso_id)
        if fecha_inicio_dt:
            certificados_q = certificados_q.filter(fecha_emision__date__gte=fecha_inicio_dt)
        if fecha_fin_dt:
            certificados_q = certificados_q.filter(fecha_emision__date__lte=fecha_fin_dt)
        total_certificados = certificados_q.count()
    except Exception:
        total_certificados = 0

    total_perfiles_gam = 0
    puntos_promedio = 0
    top_estudiantes = []
    ranking_gamificacion_completo = []
    try:
        from core.gamificacion import PerfilGamificacion

        perfiles_q = PerfilGamificacion.objects.filter(estudiante_id__in=estudiantes_q.values('id'))
        total_perfiles_gam = perfiles_q.count()
        puntos_promedio = perfiles_q.aggregate(avg=Avg('puntos_totales'))['avg'] or 0
        if incluir_detalle:
            rank_qs = (
                perfiles_q.select_related('estudiante', 'estudiante__cliente')
                .order_by('-puntos_totales')
            )
            top_estudiantes = rank_qs[:10]
            ranking_gamificacion_completo = list(rank_qs[:2000])
    except Exception:
        logger.exception('dashboard unificado: gamificacion ranking')

    try:
        from core.models import ProspectoB2B

        prospectos_q = ProspectoB2B.objects.all()
        if fecha_inicio_dt:
            prospectos_q = prospectos_q.filter(fecha_captura__date__gte=fecha_inicio_dt)
        if fecha_fin_dt:
            prospectos_q = prospectos_q.filter(fecha_captura__date__lte=fecha_fin_dt)
        total_prospectos = prospectos_q.count()
    except Exception:
        total_prospectos = 0

    total_inscripciones = total_progreso
    tasa_completacion = round((cursos_completados / total_inscripciones * 100), 1) if total_inscripciones > 0 else 0

    pulso_extra = charts_y_nps_pulso(
        estudiantes_q=estudiantes_q,
        whatsapp_q=whatsapp_q,
        fecha_fin_dt=fecha_fin_dt,
        cliente_id=cliente_id,
        curso_id=curso_id,
        fecha_inicio_dt=fecha_inicio_dt,
    )

    municipios = list(
        estudiantes_q.exclude(municipio__isnull=True)
        .exclude(municipio='')
        .values_list('municipio', flat=True)
        .distinct()
        .order_by('municipio')
    )

    return {
        'curso_id': curso_id,
        'cursos_all': cursos_all,
        'estudiantes_q': estudiantes_q,
        'progreso_q': progreso_q,
        'whatsapp_q': whatsapp_q,
        'total_estudiantes': total_estudiantes,
        'total_clientes': total_clientes,
        'progreso_por_curso': progreso_por_curso,
        'total_cursos': total_cursos,
        'total_mensajes_whatsapp': total_mensajes_whatsapp,
        'mensajes_enviados': mensajes_enviados,
        'mensajes_recibidos': mensajes_recibidos,
        'total_audios': total_audios,
        'total_agentes_ia': total_agentes_ia,
        'wa_entregados': wa_entregados,
        'wa_leidos': wa_leidos,
        'wa_en_transito': wa_en_transito,
        'wa_bot_comercial_sent': wa_bot_comercial_sent,
        'wa_bot_comercial_read': wa_bot_comercial_read,
        'total_progreso': total_progreso,
        'total_modulos_completados': total_modulos_completados,
        'cursos_completados': cursos_completados,
        'total_certificados': total_certificados,
        'total_perfiles_gam': total_perfiles_gam,
        'puntos_promedio': puntos_promedio,
        'top_estudiantes': top_estudiantes,
        'ranking_gamificacion_completo': ranking_gamificacion_completo,
        'total_prospectos': total_prospectos,
        'tasa_completacion': tasa_completacion,
        'ubicaciones_municipio': pulso_extra['ubicaciones_municipio'],
        'chart_ubicaciones_labels': pulso_extra['chart_ubicaciones_labels'],
        'chart_ubicaciones_values': pulso_extra['chart_ubicaciones_values'],
        'chart_labels': pulso_extra['chart_labels'],
        'chart_values': pulso_extra['chart_values'],
        'chart_tipos_labels': pulso_extra['chart_tipos_labels'],
        'chart_tipos_values': pulso_extra['chart_tipos_values'],
        'nps_ctx': pulso_extra['nps_ctx'],
        'municipios': municipios,
    }