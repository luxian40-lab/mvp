"""Inicio del portal (extracto R6)."""
from __future__ import annotations

from django.db.models import Count
from django.shortcuts import redirect, render

from core.analitica.models_extras import GrupoEstudiantes
from core.models import Curso, Estudiante, ProgresoEstudiante

from .capabilities import (
    categorias_pqrs_portal,
    modulos_portal,
    portal_home_url,
    portal_solo_nat,
)
from .dashboard_ops import (
    comparativa_periodos,
    narrativa_estado_programa,
    operacion_del_dia,
    resumen_dashboard_rapido,
)
from .nat_service import analitica_nat
from .timeline_service import timeline_organizacion
from .vistas_base import _agentes_hub, _portal_org, portal_login_required


@portal_login_required
def dashboard(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    from .authz import es_eki_ops
    if es_eki_ops(request):
        return redirect('/portal/ops/')
    if portal_solo_nat(org):
        return redirect(portal_home_url(org))

    mods = modulos_portal(org)
    total_estudiantes = Estudiante.objects.filter(cliente=org).count()
    total_cursos = Curso.objects.filter(cliente=org, activo=True).count()
    total_grupos = GrupoEstudiantes.objects.filter(cliente=org, activo=True).count()
    completados = ProgresoEstudiante.objects.filter(
        curso__cliente=org,
        completado=True,
    ).count()
    en_progreso = ProgresoEstudiante.objects.filter(
        curso__cliente=org,
        completado=False,
    ).count()
    cursos = Curso.objects.filter(cliente=org, activo=True).annotate(
        modulos_count=Count('modulos', distinct=True),
        estudiantes_count=Count('progresoestudiante__estudiante', distinct=True),
    ).order_by('orden')
    grupos = GrupoEstudiantes.objects.filter(cliente=org, activo=True).annotate(
        estudiantes_count=Count('estudiantes', distinct=True),
        cursos_count=Count('cursos', distinct=True),
    ).order_by('nombre')
    resumen_general = {}
    if mods['cursos']:
        # KPI slim: no llamar calcular_metricas_empresa (sigue en /portal/metricas/).
        resumen_general = resumen_dashboard_rapido(org)

    if mods['gei']:
        from .views_gei import _resumen_gei_portal

        gei_resumen = _resumen_gei_portal(org)
    else:
        gei_resumen = None
    nat_resumen = analitica_nat(org) if mods['nat'] else None

    ops = None
    comparativa = None
    estado_programa = None
    timeline_preview = []
    dashboard_charts = {}
    if mods['cursos']:
        ops = operacion_del_dia(org, categorias_pqrs=categorias_pqrs_portal(org))
        comparativa = comparativa_periodos(org)
        estado_programa = narrativa_estado_programa(ops, comparativa, resumen_general)
        timeline_preview = timeline_organizacion(org, limite=8)
        dashboard_charts = {
            'funnel_labels': ['Finalizados', 'En curso', 'No iniciados'],
            'funnel_values': [
                int(resumen_general.get('finalizados') or 0),
                int(resumen_general.get('en_curso') or 0),
                int(resumen_general.get('no_iniciados') or 0),
            ],
            'compare_labels': ['Certificados', 'PQRS', 'Completados'],
            'compare_actual': [
                int(comparativa['certificados']['actual']),
                int(comparativa['pqrs']['actual']),
                int(comparativa['completados']['actual']),
            ],
            'compare_anterior': [
                int(comparativa['certificados']['anterior']),
                int(comparativa['pqrs']['anterior']),
                int(comparativa['completados']['anterior']),
            ],
        }

    margen_resumen = None
    if mods['cursos']:
        from calculadora_margen.analytics import resumen_uso_cliente
        margen_resumen = resumen_uso_cliente(org.pk, dias=30)

    agentes_hub = _agentes_hub(org, mods)
    ce_curso = cursos.first() if mods['cursos'] else None
    if ce_curso and mods['cursos']:
        agentes_hub.append({
            'titulo': 'Course Engine',
            'categoria': 'Video IA',
            'desc': 'Genera micro-videos 16:9 con voz y lámina animada desde el brief.',
            'url': f'/portal/cursos/{ce_curso.id}/course-engine/',
            'tag': 'Generativo',
            'tono': 'purple',
        })

    anuncios = [
        {
            'titulo': 'Course Engine en el portal',
            'detalle': 'Sube material, elige voz y genera un micro-video de 15 s.',
            'url': f'/portal/cursos/{ce_curso.id}/course-engine/' if ce_curso else '/portal/cursos/',
            'tag': 'Nuevo',
        },
        {
            'titulo': 'Menú simplificado',
            'detalle': 'Inicio · Fábrica · Analítica · Soporte · Configuración — máx. 3 clics.',
            'url': '/portal/analitica/',
            'tag': 'Producto',
        },
        {
            'titulo': 'Analítica unificada',
            'detalle': 'Centro de Éxito, Cobertura, Métricas, Reportes y Gamificación en un solo hub.',
            'url': '/portal/analitica/',
            'tag': 'Guía',
        },
        {
            'titulo': 'Estructura de curso limpia',
            'detalle': 'Ver curso muestra solo módulos. Agrega uno más cuando lo necesites.',
            'url': '/portal/cursos/',
            'tag': 'Fábrica',
        },
    ]

    pu = getattr(request, 'portal_usuario', None)
    saludo_nombre = ''
    if pu and getattr(pu, 'user', None):
        saludo_nombre = (pu.user.first_name or pu.user.username or '').strip()
    if not saludo_nombre and getattr(request, 'user', None) and request.user.is_authenticated:
        saludo_nombre = (request.user.first_name or request.user.username or '').strip()

    return render(request, 'portal/dashboard.html', {
        'org': org,
        'portal_modulos': mods,
        'gei_resumen': gei_resumen,
        'nat_resumen': nat_resumen,
        'total_estudiantes': total_estudiantes,
        'total_cursos': total_cursos,
        'total_grupos': total_grupos,
        'completados': completados,
        'en_progreso': en_progreso,
        'cursos': cursos,
        'grupos': grupos,
        'resumen_general': resumen_general,
        'ops': ops,
        'comparativa': comparativa,
        'estado_programa': estado_programa,
        'timeline_preview': timeline_preview,
        'dashboard_charts': dashboard_charts,
        'margen_resumen': margen_resumen,
        'agentes_hub': agentes_hub,
        'anuncios': anuncios,
        'saludo_nombre': saludo_nombre or 'equipo',
    })
