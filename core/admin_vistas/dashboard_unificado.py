"""Contexto y payload del dashboard unificado (admin panel)."""
import logging

from core.analitica.models_extras import GrupoEstudiantes
from core.admin_vistas.dashboard_unificado_detalle import _dashboard_armar_detalle
from core.admin_vistas.dashboard_unificado_metricas import _dashboard_metricas_filtradas
from core.admin_vistas.dashboard_unificado_retencion import _contexto_dashboard_retencion
from core.models import Cliente, Curso

logger = logging.getLogger(__name__)


def _contexto_portfolio_ops(
    cliente_id, learning_section, fecha_inicio, fecha_fin, municipio_filtro,
    grupo_id=None, cargar=False,
):
    """Capas Portfolio / Glance (docs/PLAN_ANALITICA_OPS_EKI.md).

    Sin cliente: ranking. Con cliente y sin Cargar: solo sus grupos.
    Cargar arma el glance de toda la org o de un grupo de esa org.
    """
    from portal.curso_flujo_service import glance_cliente, portfolio_clientes

    clientes_all = Cliente.objects.filter(activo=True).order_by('nombre')
    ops_portfolio = None
    ops_glance = None
    grupos = GrupoEstudiantes.objects.none()
    grupo_nombre = ''
    cid = cliente_id
    gid = grupo_id
    if cid:
        org = clientes_all.filter(pk=cid).first()
        if org:
            grupos = GrupoEstudiantes.objects.filter(cliente_id=org.pk, activo=True).order_by('nombre')
            if gid and not grupos.filter(pk=gid).exists():
                gid = None
            if cargar:
                ops_glance = glance_cliente(org, grupo_id=gid)
                if gid:
                    grupo_nombre = grupos.filter(pk=gid).values_list('nombre', flat=True).first() or ''
        else:
            cid = None
            gid = None
            ops_portfolio = portfolio_clientes()
    else:
        gid = None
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
        'grupos': grupos,
        'grupo_filtro': gid,
        'ops_grupo_nombre': grupo_nombre,
        'ops_cargar': cargar,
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

    from datetime import datetime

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

    cliente_id = _to_int(
        (request.GET.get('cliente') or request.GET.get('cliente_id') or '').strip()
    )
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
            grupo_id=grupo_id,
            cargar=(request.GET.get('cargar') or '') == '1',
        )

    if tab_actual == 'retencion':
        return _contexto_dashboard_retencion(
            request,
            tab_actual=tab_actual,
            learning_section=learning_section,
            cliente_id=cliente_id,
            curso_id=curso_id,
            grupo_id=grupo_id,
            modulo_hasta_numero=modulo_hasta_numero,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            municipio_filtro=municipio_filtro,
            nps_vacio=_NPS_VACIO,
        )

    clientes_all = Cliente.objects.all().order_by('nombre')
    para_embudo = learning_section == 'embudo'
    m = _dashboard_metricas_filtradas(
        cliente_id=cliente_id,
        curso_id=curso_id,
        fecha_inicio_dt=fecha_inicio_dt,
        fecha_fin_dt=fecha_fin_dt,
        grupo_id=grupo_id,
        para_embudo=para_embudo,
        incluir_detalle=incluir_detalle,
        cursos_selector_analitica=_cursos_selector_analitica,
        charts_y_nps_pulso=_charts_y_nps_pulso,
    )
    curso_id = m['curso_id']
    cursos_all = m['cursos_all']
    estudiantes_q = m['estudiantes_q']
    progreso_q = m['progreso_q']
    whatsapp_q = m['whatsapp_q']
    total_estudiantes = m['total_estudiantes']
    total_clientes = m['total_clientes']
    progreso_por_curso = m['progreso_por_curso']
    total_cursos = m['total_cursos']
    total_mensajes_whatsapp = m['total_mensajes_whatsapp']
    mensajes_enviados = m['mensajes_enviados']
    mensajes_recibidos = m['mensajes_recibidos']
    total_audios = m['total_audios']
    total_agentes_ia = m['total_agentes_ia']
    wa_entregados = m['wa_entregados']
    wa_leidos = m['wa_leidos']
    wa_en_transito = m['wa_en_transito']
    wa_bot_comercial_sent = m['wa_bot_comercial_sent']
    wa_bot_comercial_read = m['wa_bot_comercial_read']
    total_progreso = m['total_progreso']
    total_modulos_completados = m['total_modulos_completados']
    cursos_completados = m['cursos_completados']
    total_certificados = m['total_certificados']
    total_perfiles_gam = m['total_perfiles_gam']
    puntos_promedio = m['puntos_promedio']
    top_estudiantes = m['top_estudiantes']
    ranking_gamificacion_completo = m['ranking_gamificacion_completo']
    total_prospectos = m['total_prospectos']
    tasa_completacion = m['tasa_completacion']
    ubicaciones_municipio = m['ubicaciones_municipio']
    chart_ubicaciones_labels = m['chart_ubicaciones_labels']
    chart_ubicaciones_values = m['chart_ubicaciones_values']
    chart_labels = m['chart_labels']
    chart_values = m['chart_values']
    chart_tipos_labels = m['chart_tipos_labels']
    chart_tipos_values = m['chart_tipos_values']
    nps_ctx = m['nps_ctx']
    municipios = m['municipios']

    estudiantes_detalle = []
    clientes_detalle = []
    tickets_soporte = []
    if incluir_detalle:
        estudiantes_detalle, clientes_detalle, tickets_soporte = _dashboard_armar_detalle(
            estudiantes_q=estudiantes_q,
            progreso_q=progreso_q,
            whatsapp_q=whatsapp_q,
            clientes_all=clientes_all,
            cliente_id=cliente_id,
            curso_id=curso_id,
            fecha_inicio_dt=fecha_inicio_dt,
            fecha_fin_dt=fecha_fin_dt,
            municipio_filtro=municipio_filtro,
            modulo_hasta_numero=modulo_hasta_numero,
        )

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
