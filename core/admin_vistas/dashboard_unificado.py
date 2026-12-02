"""Contexto y payload del dashboard unificado (admin panel)."""
import logging

from core.analitica.models_extras import GrupoEstudiantes
from core.models import (
    Cliente,
    Curso,
    Estudiante,
    ModuloCompletado,
    ProgresoEstudiante,
    WhatsappLog,
)

logger = logging.getLogger(__name__)


def _contexto_portfolio_ops(cliente_id, learning_section, fecha_inicio, fecha_fin, municipio_filtro):
    """Capas Portfolio / Glance (docs/PLAN_ANALITICA_OPS_EKI.md)."""
    from portal.curso_flujo_service import glance_cliente, portfolio_clientes

    clientes_all = Cliente.objects.filter(activo=True).order_by('nombre')
    ops_portfolio = None
    ops_glance = None
    cid = cliente_id
    if cid:
        org = clientes_all.filter(pk=cid).first()
        if org:
            ops_glance = glance_cliente(org)
        else:
            cid = None
            ops_portfolio = portfolio_clientes()
    else:
        ops_portfolio = portfolio_clientes()

    context = {
        'tab_actual': 'portfolio',
        'learning_section': learning_section,
        'clientes': clientes_all,
        'cursos': Curso.objects.none(),
        'cursos_retencion': Curso.objects.none(),
        'cliente_filtro': cid,
        'curso_filtro': None,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'municipios': [],
        'municipio_filtro': municipio_filtro,
        'grupos': GrupoEstudiantes.objects.none(),
        'grupo_filtro': None,
        'modulo_hasta_filtro': None,
        'ops_portfolio': ops_portfolio,
        'ops_glance': ops_glance,
        'retencion_data': None,
        'clientes_detalle': [],
        'estudiantes_detalle': [],
        'tickets_soporte': [],
        'eventos_ia_recientes': [],
        'embudo_learning': None,
        'resumen_payload_json': '{}',
        'chart_labels': '[]',
        'chart_values': '[]',
        'chart_ubicaciones_labels': '[]',
        'chart_ubicaciones_values': '[]',
        'chart_tipos_labels': '[]',
        'chart_tipos_values': '[]',
        'programa_uso': None,
        'programa_metricas': None,
        'pulso_nps': None,
        'detalle_cargado': False,
        'territorio_data': None,
        'nat_data': None,
        'ai_ops_data': None,
    }
    return context, {}


def _construir_dashboard_unificado_contexto(request, incluir_detalle=True):
    """Construye contexto y payload JSON del dashboard unificado usando filtros consistentes."""
    from core.views.admin_panel import _NPS_VACIO, _adjuntar_learning_extra, _charts_y_nps_pulso, _cursos_selector_analitica

    from datetime import datetime, timedelta
    from django.db.models import Avg, Count, Q
    from django.db.models.functions import TruncDate
    from django.utils import timezone
    import json

    def _to_int(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _to_date(value):
        if not value:
            return None
        try:
            return datetime.strptime(value, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return None

    cliente_id = _to_int((request.GET.get('cliente') or '').strip())
    curso_id = _to_int((request.GET.get('curso') or '').strip())
    fecha_inicio_raw = (request.GET.get('fecha_inicio') or '').strip()
    fecha_fin_raw = (request.GET.get('fecha_fin') or '').strip()
    municipio_filtro = (request.GET.get('municipio') or '').strip()
    # Sin ?tab= → portfolio (DASHBOARD_DEFAULT_TAB). No forzar executive aquí.
    tab_raw = (request.GET.get('tab') or '').strip().lower()
    from core.domains.dashboard import resolve_dashboard_tab, resolve_learning_section

    tab_actual = resolve_dashboard_tab(tab_raw)
    learning_section = resolve_learning_section(tab_raw, request.GET.get('section'))
    grupo_id = _to_int((request.GET.get('grupo_id') or request.GET.get('grupo') or '').strip())
    modulo_hasta_numero = _to_int((request.GET.get('modulo_hasta') or '').strip())

    fecha_inicio_dt = _to_date(fecha_inicio_raw)
    fecha_fin_dt = _to_date(fecha_fin_raw)
    if fecha_inicio_dt and fecha_fin_dt and fecha_inicio_dt > fecha_fin_dt:
        fecha_inicio_dt, fecha_fin_dt = fecha_fin_dt, fecha_inicio_dt

    fecha_inicio = fecha_inicio_dt.isoformat() if fecha_inicio_dt else ''
    fecha_fin = fecha_fin_dt.isoformat() if fecha_fin_dt else ''

    if tab_actual == 'portfolio':
        return _contexto_portfolio_ops(
            cliente_id, learning_section, fecha_inicio, fecha_fin, municipio_filtro,
        )

    # Retención: contexto liviano (evita recalcular Executive/Learning completo).
    if tab_actual == 'retencion':
        from core.puentes import analitica_retencion_portal

        clientes_all = Cliente.objects.all().order_by('nombre')
        cursos_all = Curso.objects.filter(activo=True).order_by('orden', 'nombre')
        if cliente_id:
            cursos_all = cursos_all.filter(cliente_id=cliente_id)
            if curso_id and not cursos_all.filter(pk=curso_id).exists():
                curso_id = None
        grupos_qs = GrupoEstudiantes.objects.all().order_by('nombre')
        if cliente_id:
            grupos_qs = grupos_qs.filter(cliente_id=cliente_id)

        retencion_data = None
        if cliente_id:
            org = Cliente.objects.filter(pk=cliente_id, activo=True).first()
            if org:
                desde_ret = (request.GET.get('desde') or fecha_inicio or '').strip() or None
                hasta_ret = (request.GET.get('hasta') or fecha_fin or '').strip() or None
                retencion_data = analitica_retencion_portal(
                    org,
                    curso_id=curso_id,
                    grupo_id=grupo_id,
                    desde=desde_ret,
                    hasta=hasta_ret,
                )

        context = {
            'tab_actual': tab_actual,
            'learning_section': learning_section,
            'clientes': Cliente.objects.all().order_by('nombre'),
            'cursos': cursos_all,
            'cursos_retencion': cursos_all,
            'cliente_filtro': cliente_id,
            'curso_filtro': curso_id,
            'fecha_inicio': fecha_inicio,
            'fecha_fin': fecha_fin,
            'municipios': [],
            'municipio_filtro': municipio_filtro,
            'grupos': grupos_qs,
            'grupo_filtro': grupo_id,
            'modulo_hasta_filtro': modulo_hasta_numero,
            'retencion_data': retencion_data,
            'clientes_detalle': [],
            'estudiantes_detalle': [],
            'tickets_soporte': [],
            'eventos_ia_recientes': [],
            'embudo_learning': None,
            'resumen_payload_json': '{}',
            'chart_labels': '[]',
            'chart_values': '[]',
            'chart_ubicaciones_labels': '[]',
            'chart_ubicaciones_values': '[]',
            'chart_tipos_labels': '[]',
            'chart_tipos_values': '[]',
            'total_cursos': 0,
            'total_clientes': 0,
            'total_estudiantes': 0,
            'total_mensajes_whatsapp': 0,
            'mensajes_enviados': 0,
            'mensajes_recibidos': 0,
            'wa_entregados': 0,
            'wa_leidos': 0,
            'wa_en_transito': 0,
            'wa_bot_comercial_sent': 0,
            'wa_bot_comercial_read': 0,
            'total_audios': 0,
            'total_agentes_ia': 0,
            'total_progreso': 0,
            'total_modulos_completados': 0,
            'cursos_completados': 0,
            'total_certificados': 0,
            'total_perfiles_gam': 0,
            'puntos_promedio': 0,
            'top_estudiantes': [],
            'ranking_gamificacion_completo': [],
            'total_prospectos': 0,
            'tasa_completacion': 0,
            'ubicaciones_municipio': [],
            'progreso_por_curso': [],
            **_NPS_VACIO,
        }
        return context, {}

    clientes_all = Cliente.objects.all().order_by('nombre')
    # Embudo: sin vitrina/carrusel. Otras pestañas: con org, solo cursos de esa org.
    para_embudo = learning_section == 'embudo'
    cursos_all = _cursos_selector_analitica(cliente_id=cliente_id, para_embudo=para_embudo)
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
        from ..certificados.models_certificados import Certificado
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
        from ..gamificacion import PerfilGamificacion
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
        from ..models import ProspectoB2B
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

    pulso_extra = _charts_y_nps_pulso(
        estudiantes_q=estudiantes_q,
        whatsapp_q=whatsapp_q,
        fecha_fin_dt=fecha_fin_dt,
        cliente_id=cliente_id,
        curso_id=curso_id,
        fecha_inicio_dt=fecha_inicio_dt,
    )
    ubicaciones_municipio = pulso_extra['ubicaciones_municipio']
    chart_ubicaciones_labels = pulso_extra['chart_ubicaciones_labels']
    chart_ubicaciones_values = pulso_extra['chart_ubicaciones_values']
    chart_labels = pulso_extra['chart_labels']
    chart_values = pulso_extra['chart_values']
    chart_tipos_labels = pulso_extra['chart_tipos_labels']
    chart_tipos_values = pulso_extra['chart_tipos_values']
    nps_ctx = pulso_extra['nps_ctx']

    municipios = list(
        estudiantes_q.exclude(municipio__isnull=True)
        .exclude(municipio='')
        .values_list('municipio', flat=True)
        .distinct()
        .order_by('municipio')
    )

    estudiantes_detalle = []
    clientes_detalle = []
    tickets_soporte = []
    if incluir_detalle:
        est_q = estudiantes_q.select_related('cliente').prefetch_related('grupos')
        if municipio_filtro:
            est_q = est_q.filter(municipio=municipio_filtro)

        est_ids = list(est_q[:200].values_list('id', flat=True))

        puntos_map = {}
        try:
            from ..gamificacion import PerfilGamificacion as PG_detail
            puntos_map = dict(
                PG_detail.objects.filter(estudiante_id__in=est_ids).values_list('estudiante_id', 'puntos_totales')
            )
        except Exception:
            puntos_map = {}

        progresos_rows = (
            progreso_q.filter(estudiante_id__in=est_ids)
            .select_related('estudiante', 'estudiante__cliente', 'curso', 'modulo_actual')
            .prefetch_related('estudiante__grupos')
            .annotate(
                total_mods=Count('curso__modulos', distinct=True),
                mods_comp=Count('modulos_completados', distinct=True),
            )
            .order_by('estudiante__nombre', 'curso__nombre')
        )

        seen_estudiante_sin_progreso = set()
        from core.curso.drip_schedule import avance_sobre_modulos, estudiante_llego_hasta_modulo, modulos_para_metricas

        for progreso in progresos_rows:
            est = progreso.estudiante
            if modulo_hasta_numero is not None and not estudiante_llego_hasta_modulo(progreso, modulo_hasta_numero):
                continue
            seen_estudiante_sin_progreso.add(est.id)
            total_mods = progreso.total_mods or 0
            mods_comp = progreso.mods_comp or 0
            avance = round(mods_comp / total_mods * 100) if total_mods > 0 else 0
            mods_drip = modulos_para_metricas(
                est,
                progreso.curso,
                modulo_hasta_numero=modulo_hasta_numero,
                usar_drip_calendario=modulo_hasta_numero is None,
            )
            comps_drip, total_drip, avance_drip = avance_sobre_modulos(progreso, mods_drip)
            if progreso.completado:
                estado_avance = 'Completado'
                modulo_txt = 'Curso completado'
            elif progreso.modulo_actual_id and progreso.modulo_actual:
                estado_avance = 'En curso'
                m = progreso.modulo_actual
                modulo_txt = f'M{m.numero} · {m.titulo}'
            elif avance > 0:
                estado_avance = 'En curso'
                modulo_txt = f'En curso ({mods_comp}/{total_mods} módulos)'
            else:
                estado_avance = 'Sin avance'
                modulo_txt = 'Sin iniciar'
            grupos_txt = ', '.join(sorted(g.nombre for g in est.grupos.all())) or '-'
            estudiantes_detalle.append({
                'nombre': est.nombre,
                'cedula': est.cedula,
                'telefono': (est.telefono or '').strip() or '-',
                'organizacion': est.cliente.nombre if est.cliente else '-',
                'municipio': est.municipio or '-',
                'curso': progreso.curso.nombre if progreso.curso_id else '-',
                'modulo_actual': modulo_txt,
                'modulos_completados': f'{mods_comp}/{total_mods}' if total_mods else '-',
                'modulos_drip': f'{comps_drip}/{total_drip}' if total_drip else '-',
                'avance': avance,
                'avance_drip': avance_drip,
                'puntos': puntos_map.get(est.id, 0),
                'grupos': grupos_txt,
                'estado_avance': estado_avance,
            })

        for est in est_q.filter(id__in=est_ids).exclude(id__in=seen_estudiante_sin_progreso):
            grupos_txt = ', '.join(sorted(g.nombre for g in est.grupos.all())) or '-'
            estudiantes_detalle.append({
                'nombre': est.nombre,
                'cedula': est.cedula,
                'telefono': (est.telefono or '').strip() or '-',
                'organizacion': est.cliente.nombre if est.cliente else '-',
                'municipio': est.municipio or '-',
                'curso': '-',
                'modulo_actual': '-',
                'modulos_completados': '-',
                'modulos_drip': '-',
                'avance': 0,
                'avance_drip': 0,
                'puntos': puntos_map.get(est.id, 0),
                'grupos': grupos_txt,
                'estado_avance': 'Sin inscripción',
            })

        clientes_iter = clientes_all if not cliente_id else clientes_all.filter(id=cliente_id)
        for c in clientes_iter:
            est_cliente = estudiantes_q.filter(cliente=c)
            n_est = est_cliente.count()
            tels = est_cliente.exclude(telefono='').values_list('telefono', flat=True)
            progreso_cliente = progreso_q.filter(estudiante__cliente=c)

            whatsapp_cliente = whatsapp_q.filter(
                Q(estudiante__cliente=c) | Q(telefono__in=tels)
            ).distinct()

            clientes_detalle.append({
                'nombre': c.nombre,
                'cursos': progreso_cliente.values('curso_id').distinct().count(),
                'estudiantes': n_est,
                'uso_audio': whatsapp_cliente.filter(es_audio=True).count(),
                'uso_ia': whatsapp_cliente.filter(agente_usado__isnull=False).exclude(agente_usado='').count(),
                'cursos_completados': progreso_cliente.filter(completado=True).count(),
            })

        try:
            from ..models import SolicitudSoporte
            tickets_soporte_q = SolicitudSoporte.objects.select_related('estudiante')
            if cliente_id:
                tickets_soporte_q = tickets_soporte_q.filter(estudiante__cliente_id=cliente_id)
            if curso_id:
                tickets_soporte_q = tickets_soporte_q.filter(estudiante__progresos__curso_id=curso_id).distinct()
            if fecha_inicio_dt:
                tickets_soporte_q = tickets_soporte_q.filter(fecha_solicitud__date__gte=fecha_inicio_dt)
            if fecha_fin_dt:
                tickets_soporte_q = tickets_soporte_q.filter(fecha_solicitud__date__lte=fecha_fin_dt)
            tickets_soporte = tickets_soporte_q.order_by('-fecha_solicitud')[:50]
        except Exception:
            tickets_soporte = []

    grupos_qs = GrupoEstudiantes.objects.all().order_by('nombre')
    if cliente_id:
        grupos_qs = grupos_qs.filter(cliente_id=cliente_id)

    resumen_payload = {
        'success': True,
        'generated_at': timezone.now().isoformat(),
        'kpis': {
            'total_cursos': int(total_cursos),
            'total_clientes': int(total_clientes),
            'total_estudiantes': int(total_estudiantes),
            'total_mensajes_whatsapp': int(total_mensajes_whatsapp),
            'mensajes_enviados': int(mensajes_enviados),
            'mensajes_recibidos': int(mensajes_recibidos),
            'wa_entregados': int(wa_entregados),
            'wa_leidos': int(wa_leidos),
            'wa_en_transito': int(wa_en_transito),
            'wa_bot_comercial_sent': int(wa_bot_comercial_sent),
            'wa_bot_comercial_read': int(wa_bot_comercial_read),
            'total_audios': int(total_audios),
            'total_agentes_ia': int(total_agentes_ia),
            'total_progreso': int(total_progreso),
            'total_modulos_completados': int(total_modulos_completados),
            'cursos_completados': int(cursos_completados),
            'total_certificados': int(total_certificados),
            'total_perfiles_gam': int(total_perfiles_gam),
            'puntos_promedio': round(float(puntos_promedio), 1),
            'total_prospectos': int(total_prospectos),
            'tasa_completacion': float(tasa_completacion),
            **nps_ctx,
        },
        'chart_mensajes': {
            'labels': chart_labels,
            'values': chart_values,
        },
        'chart_ubicaciones': {
            'labels': chart_ubicaciones_labels,
            'values': chart_ubicaciones_values,
        },
        'chart_tipos': {
            'labels': chart_tipos_labels,
            'values': chart_tipos_values,
        },
    }

    eventos_ia_recientes = []
    try:
        from core.models import EventoIA

        eventos_ia_recientes = list(
            EventoIA.objects.select_related('estudiante', 'curso', 'modulo')
            .order_by('-created_at')[:20]
        )
    except Exception:
        eventos_ia_recientes = []

    context = {
        'total_cursos': total_cursos,
        'total_clientes': total_clientes,
        'total_estudiantes': total_estudiantes,
        'total_mensajes_whatsapp': total_mensajes_whatsapp,
        'mensajes_enviados': mensajes_enviados,
        'mensajes_recibidos': mensajes_recibidos,
        'wa_entregados': wa_entregados,
        'wa_leidos': wa_leidos,
        'wa_en_transito': wa_en_transito,
        'wa_bot_comercial_sent': wa_bot_comercial_sent,
        'wa_bot_comercial_read': wa_bot_comercial_read,
        'total_audios': total_audios,
        'total_agentes_ia': total_agentes_ia,
        'total_progreso': total_progreso,
        'total_modulos_completados': total_modulos_completados,
        'cursos_completados': cursos_completados,
        'total_certificados': total_certificados,
        'total_perfiles_gam': total_perfiles_gam,
        'puntos_promedio': round(puntos_promedio, 1),
        'top_estudiantes': top_estudiantes,
        'ranking_gamificacion_completo': ranking_gamificacion_completo,
        'total_prospectos': total_prospectos,
        'tasa_completacion': tasa_completacion,
        **nps_ctx,
        'ubicaciones_municipio': ubicaciones_municipio,
        'progreso_por_curso': progreso_por_curso,
        **nps_ctx,
        'chart_labels': json.dumps(chart_labels),
        'chart_values': json.dumps(chart_values),
        'chart_ubicaciones_labels': json.dumps(chart_ubicaciones_labels),
        'chart_ubicaciones_values': json.dumps(chart_ubicaciones_values),
        'chart_tipos_labels': json.dumps(chart_tipos_labels),
        'chart_tipos_values': json.dumps(chart_tipos_values),
        'resumen_payload_json': json.dumps(resumen_payload),
        'clientes': clientes_all,
        'cursos': cursos_all,
        'cliente_filtro': cliente_id,
        'curso_filtro': curso_id,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'municipios': municipios,
        'municipio_filtro': municipio_filtro,
        'tab_actual': tab_actual,
        'learning_section': learning_section,
        'grupos': grupos_qs,
        'grupo_filtro': grupo_id,
        'modulo_hasta_filtro': modulo_hasta_numero,
        'clientes_detalle': clientes_detalle,
        'estudiantes_detalle': estudiantes_detalle,
        'tickets_soporte': tickets_soporte,
        'eventos_ia_recientes': eventos_ia_recientes,
        'retencion_data': None,
        'cursos_retencion': Curso.objects.none(),
        'embudo_learning': None,
    }

    _adjuntar_learning_extra(
        context,
        learning_section=learning_section,
        cliente_id=cliente_id,
        curso_id=curso_id,
        grupo_id=grupo_id,
        fecha_inicio_dt=fecha_inicio_dt,
        fecha_fin_dt=fecha_fin_dt,
    )

    return context, resumen_payload
