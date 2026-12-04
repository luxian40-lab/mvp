import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.models import (
    CampanaUnica,
    Curso,
    Estudiante,
    MetaMetricaEmpresa,
    Modulo,
    ProgresoEstudiante,
    RespuestaCampanaUnica,
    SolicitudSoporte,
)
from core.certificados.models_certificados import Certificado
from core.campanas.campana_respuestas import destinatarios_efectivos_qs
from core.analitica.models_extras import GrupoEstudiantes
from core.curso.drip_schedule import max_modulo_alcanzado
from core.analitica.metricas_empresa import calcular_metricas_empresa
from .authz import requiere_portal_admin
from .curso_flujo_service import embudo_curso_portal
from .capabilities import (
    categorias_pqrs_portal,
    modulos_portal,
    portal_home_url,
    portal_solo_nat,
    puede_editar_config_gei_portal,
    requiere_modulo,
)
from .gei_config import (
    formulario_editable_por_org,
    obtener_formulario_org,
    queryset_formularios_org,
)
from .nat_documentos import crear_documento_nat, listar_documentos_nat
from .metricas_ejecutivas import detalle_estudiantes_learning, resumen_ejecutivo_portal
from .retencion_service import analitica_retencion_portal
from .agente_retencion import responder_agente_retencion
from .inscritos_curso import curso_de_la_org, inscritos_curso
from .metricas_curso import metricas_cursos
from .ranking_portal import ranking_portal
from .uso_ia_agentes import uso_ia_por_persona
from .uso_plataforma import uso_plataforma
from .exports import (
    filas_reenganche_sin_modulo,
    respuesta_excel_avance_estudiantes,
    respuesta_excel_plantilla,
    validar_filtros_export,
)
from .gei_exports import respuesta_excel_fichas_gei
from .gei_service import analitica_gei, parse_filtros_gei
from .gei_sandbox import (
    GEI_SANDBOX_CUPOS_DEFAULT,
    aplicar_post_sandbox,
    asegurar_cupos_sandbox,
    queryset_sandbox_org,
    resumen_slot,
)
from .nat_service import analitica_nat
from .middleware import PORTAL_SESSION_KEY
from .utils import limpiar_numero_whatsapp, enviar_whatsapp_respuesta
from .dashboard_ops import (
    comparativa_periodos,
    narrativa_estado_programa,
    operacion_del_dia,
    resumen_dashboard_rapido,
)
from .timeline_service import timeline_organizacion
from .models import PortalFeedback, PortalUsuario
from .rag_curso_service import crear_documento_curso, listar_documentos_curso_org
from .gei_factores import filas_factores_portal
from .tenancy import scoped_to_org


def _portal_org(request):
    if not getattr(request, 'portal_usuario', None):
        return None
    return request.portal_usuario.organizacion


def _estudiantes_org(org):
    return scoped_to_org(Estudiante.objects.all(), org).annotate(
        cursos_count=Count('progresos__curso', distinct=True),
    ).order_by('nombre')


def portal_login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not getattr(request, 'portal_usuario', None):
            return redirect('/portal/login/')
        return view_func(request, *args, **kwargs)

    return wrapper


def _filtrar_pqrs_por_tipo_proyecto(queryset, org):
    categorias = categorias_pqrs_portal(org)
    if categorias is None:
        return queryset
    return queryset.filter(categoria__in=categorias)


def portal_login(request):
    if getattr(request, 'portal_usuario', None):
        org = request.portal_usuario.organizacion
        if request.portal_usuario.debe_cambiar_credenciales:
            return redirect('/portal/primer-acceso/')
        from .provision import destino_post_autenticacion
        return redirect(destino_post_autenticacion(request.portal_usuario))

    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        from portal.portal_auth import iniciar_sesion_portal, portal_usuario_de_user, puede_acceder_portal
        from .provision import destino_post_autenticacion

        pu = portal_usuario_de_user(user) if user else None
        if user and user.is_superuser:
            # Nunca degradar ni mezclar: superadmin solo en admin.*
            error = (
                'Esta cuenta es superadmin de eki. '
                'Entrá en admin.eki.technology — no uses esa contraseña en el portal.'
            )
        elif puede_acceder_portal(pu):
            iniciar_sesion_portal(request, pu)
            if pu.debe_cambiar_credenciales:
                return redirect('/portal/primer-acceso/')
            return redirect(destino_post_autenticacion(pu))
        else:
            error = 'Credenciales incorrectas o usuario sin acceso al portal.'
    return render(request, 'portal/login.html', {'error': error})


@portal_login_required
def portal_primer_acceso(request):
    """Obligatorio la primera vez: nombre + contraseña nueva."""
    from .forms_usuarios import PrimerAccesoPortalForm
    from .provision import completar_primer_acceso, destino_post_autenticacion

    pu = getattr(request, 'portal_usuario', None)
    if not pu:
        return redirect('/portal/login/')
    if not pu.debe_cambiar_credenciales:
        return redirect(destino_post_autenticacion(pu))

    error = None
    form = PrimerAccesoPortalForm(
        request.POST or None,
        initial={
            'first_name': pu.user.first_name,
            'last_name': pu.user.last_name,
        },
    )
    if request.method == 'POST' and form.is_valid():
        completar_primer_acceso(
            pu,
            first_name=form.cleaned_data['first_name'],
            last_name=form.cleaned_data.get('last_name', ''),
            password=form.cleaned_data['password1'],
        )
        pu.refresh_from_db()
        return redirect(destino_post_autenticacion(pu))
    elif request.method == 'POST':
        error = form.errors.as_text() or 'Revisa los datos.'

    return render(request, 'portal/primer_acceso.html', {
        'form': form,
        'error': error,
        'org': pu.organizacion,
        'username': pu.user.username,
    })


def portal_logout(request):
    request.session.pop(PORTAL_SESSION_KEY, None)
    return redirect('/portal/login/')


def _agentes_hub(org, mods: dict) -> list[dict]:
    """Tarjetas estilo AI Skills Toolbox — todos los agentes/herramientas del portal."""
    items: list[dict] = []
    if mods.get('nat'):
        items.append({
            'titulo': 'Agente Nat',
            'categoria': 'Comercial',
            'desc': 'Agrónoma IA en WhatsApp: catálogo, precios y conversaciones.',
            'url': '/portal/nat/',
            'tag': 'IA comercial',
            'tono': 'purple',
        })
    if mods.get('cursos'):
        items.extend([
            {
                'titulo': 'Calculadora de margen',
                'categoria': 'Finanzas',
                'desc': 'Costos, margen y simulación de precio para estudiantes.',
                'url': '/portal/margen/',
                'tag': 'Herramienta',
                'tono': 'green',
            },
            {
                'titulo': 'Centro de Éxito',
                'categoria': 'Retención',
                'desc': 'Riesgo, reenganche y agente de retención para coordinadores.',
                'url': '/portal/retencion/',
                'tag': 'IA predictiva',
                'tono': 'blue',
            },
            {
                'titulo': 'Conocimiento curso',
                'categoria': 'RAG',
                'desc': 'Documentos e IA por curso — base para Course Engine y PQRS.',
                'url': '/portal/conocimiento/',
                'tag': 'RAG',
                'tono': 'neutral',
            },
        ])
    if mods.get('gei'):
        items.append({
            'titulo': 'Inventario GEI',
            'categoria': 'Sostenibilidad',
            'desc': 'Fichas, formularios y emisiones de huella.',
            'url': '/portal/gei/',
            'tag': 'GEI',
            'tono': 'green',
        })
    return items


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

    gei_resumen = _resumen_gei_portal(org) if mods['gei'] else None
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


def _resumen_gei_portal(org):
    try:
        from django.db.models import Q

        from formulario.models import FichaGEI
    except ImportError:
        return None
    # Autoreparar huérfanas visibles
    FichaGEI.objects.filter(
        cliente__isnull=True, estudiante__cliente_id=org.pk
    ).update(cliente_id=org.pk)
    qs = FichaGEI.objects.filter(
        Q(cliente_id=org.pk) | Q(estudiante__cliente_id=org.pk)
    )
    total = qs.count()
    if not total:
        return {'total': 0, 'completas': 0, 'promedio_pct': 0}
    fichas = list(qs.order_by('-fecha_update')[:500])
    completas = sum(1 for f in fichas if f.completitud_pct >= 100)
    promedio = round(sum(f.completitud_pct for f in fichas) / len(fichas), 1)
    return {'total': total, 'completas': completas, 'promedio_pct': promedio}


@portal_login_required
@requiere_modulo('gei')
def portal_gei(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    filtros = parse_filtros_gei(request, org)
    try:
        page = max(1, int(request.GET.get('page', 1)))
    except (TypeError, ValueError):
        page = 1
    data = analitica_gei(org, filtros, page=page)
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('nombre')

    ctx = {
        'org': org,
        'cursos': cursos,
        'filtros': filtros,
        **data,
        'dist_chart_labels': json.dumps(data.get('dist_chart_labels', []), ensure_ascii=False),
        'dist_chart_values': json.dumps(data.get('dist_chart_values', [])),
        'vars_chart_labels': json.dumps(data.get('vars_chart_labels', []), ensure_ascii=False),
        'vars_chart_values': json.dumps(data.get('vars_chart_values', [])),
    }
    return render(request, 'portal/gei.html', ctx)


@portal_login_required
@requiere_modulo('gei')
def portal_gei_exportar(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    filtros = parse_filtros_gei(request, org)
    slug = (org.nombre or 'org')[:24].replace(' ', '_')
    return respuesta_excel_fichas_gei(org, filtros, nombre_archivo=f'gei_{slug}.xlsx')


@portal_login_required
@requiere_modulo('gei')
def portal_gei_sandbox(request):
    """Cupos de ensayo GEI: editar ficha completa y ver margen de error vs referencia."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_editar = puede_editar_config_gei_portal(request.portal_usuario)
    if request.method == 'POST' and puede_editar and request.POST.get('accion') == 'asegurar':
        asegurar_cupos_sandbox(org, cupos=GEI_SANDBOX_CUPOS_DEFAULT)
        return redirect('/portal/gei/sandbox/')

    slots = [resumen_slot(f) for f in queryset_sandbox_org(org)]
    if len(slots) < GEI_SANDBOX_CUPOS_DEFAULT and puede_editar:
        # Auto-provisiona la primera vez que entra un admin/profesor
        asegurar_cupos_sandbox(org, cupos=GEI_SANDBOX_CUPOS_DEFAULT)
        slots = [resumen_slot(f) for f in queryset_sandbox_org(org)]

    return render(request, 'portal/gei_sandbox.html', {
        'org': org,
        'slots': slots,
        'cupos': GEI_SANDBOX_CUPOS_DEFAULT,
        'puede_editar': puede_editar,
    })


@portal_login_required
@requiere_modulo('gei')
def portal_gei_sandbox_editar(request, ficha_id):
    from django.db.models import Q

    from formulario.models import FichaGEI

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    ficha = get_object_or_404(
        FichaGEI.objects.select_related('estudiante', 'curso', 'resultado').filter(
            es_sandbox=True,
        ).filter(Q(cliente_id=org.pk) | Q(estudiante__cliente_id=org.pk)),
        pk=ficha_id,
    )
    puede_editar = puede_editar_config_gei_portal(request.portal_usuario)
    ok = False
    errores = []

    if request.method == 'POST' and puede_editar:
        errores = aplicar_post_sandbox(ficha, request.POST)
        if not errores:
            ficha.refresh_from_db()
            ok = True
    elif request.method == 'POST':
        errores = ['Solo administrador o profesor del portal pueden guardar el sandbox.']

    resumen = resumen_slot(ficha)
    return render(request, 'portal/gei_sandbox_editar.html', {
        'org': org,
        'ficha': ficha,
        'resultado': getattr(ficha, 'resultado', None),
        'resumen': resumen,
        'puede_editar': puede_editar,
        'ok': ok,
        'errores': errores,
        'tipos_combustible': FichaGEI.TIPO_COMBUSTIBLE,
        'tipos_fertilizante': FichaGEI.TIPO_FERTILIZANTE,
        'tipos_cultivo': FichaGEI.TIPO_CULTIVO,
        'manejos_residuos': FichaGEI.MANEJO_RESIDUOS,
    })


@portal_login_required
@requiere_modulo('gei')
def portal_gei_detalle(request, ficha_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    try:
        from django.db.models import Q

        from formulario.models import FichaGEI
    except ImportError:
        return redirect('/portal/gei/')

    from portal.gei_desglose import desglose_calculo_ficha

    FichaGEI.objects.filter(
        cliente__isnull=True, estudiante__cliente_id=org.pk, pk=ficha_id
    ).update(cliente_id=org.pk)

    ficha = get_object_or_404(
        FichaGEI.objects.select_related('estudiante', 'curso', 'resultado').filter(
            Q(cliente_id=org.pk) | Q(estudiante__cliente_id=org.pk)
        ),
        pk=ficha_id,
    )
    puede_editar = puede_editar_config_gei_portal(request.portal_usuario)
    ref_ok = False
    ref_errores: list[str] = []

    if request.method == 'POST' and puede_editar and request.POST.get('accion') == 'guardar_referencia':
        raw = (request.POST.get('referencia_balance_tco2e') or '').strip()
        if raw == '':
            ficha.referencia_balance_tco2e = None
            ficha.save(update_fields=['referencia_balance_tco2e', 'fecha_update'])
            ref_ok = True
        else:
            try:
                ficha.referencia_balance_tco2e = float(raw.replace(',', '.'))
                ficha.save(update_fields=['referencia_balance_tco2e', 'fecha_update'])
                ref_ok = True
            except ValueError:
                ref_errores.append('Referencia inválida: use un número (t CO₂e/año).')
        ficha.refresh_from_db()

    resultado = getattr(ficha, 'resultado', None)
    desglose = desglose_calculo_ficha(ficha)
    variables = []
    for campo, label in (
        ('nombre_finca', 'Finca'),
        ('area_ha', 'Área (ha)'),
        ('num_plantas', 'Plantas'),
        ('tipo_fertilizante', 'Tipo fertilizante'),
        ('fertilizante_kg', 'Fertilizante (kg)'),
        ('concentracion_n_pct', '% N'),
        ('tipo_combustible', 'Tipo combustible'),
        ('combustible_gal', 'Combustible (gal)'),
        ('energia_kwh', 'Energía (kWh)'),
        ('anio_datos_energia', 'Año energía'),
        ('residuos_ton', 'Residuos (ton)'),
        ('manejo_residuos', 'Manejo residuos'),
        ('produccion_kg', 'Producción (kg)'),
        ('tiene_bosque', '¿Tiene bosque?'),
        ('area_bosque_ha', 'Bosque (ha)'),
    ):
        val = getattr(ficha, campo, None)
        if campo == 'tiene_bosque':
            if val is True:
                val = 'Sí'
            elif val is False:
                val = 'No'
            else:
                val = '—'
        elif campo in ('tipo_fertilizante', 'tipo_combustible', 'manejo_residuos') and val:
            getter = getattr(ficha, f'get_{campo}_display', None)
            val = getter() if callable(getter) else val
        variables.append({'label': label, 'valor': val if val not in (None, '') else '—'})

    return render(request, 'portal/gei_detalle.html', {
        'org': org,
        'ficha': ficha,
        'resultado': resultado,
        'variables': variables,
        'desglose': desglose,
        'puede_editar': puede_editar,
        'ref_ok': ref_ok,
        'ref_errores': ref_errores,
    })


def _modulo_facilitador_ia(org):
    mods = modulos_portal(org)
    return mods.get('cursos') or mods.get('gei')


@portal_login_required
@requiere_modulo('gei')
def portal_gei_formularios(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    formularios = []
    for f in queryset_formularios_org(org):
        formularios.append({
            'obj': f,
            'editable': formulario_editable_por_org(f, org, portal_usuario=request.portal_usuario),
            'pasos': f.flujo_pasos.count(),
        })

    return render(request, 'portal/gei_formularios.html', {
        'org': org,
        'formularios': formularios,
        'puede_editar': puede_editar_config_gei_portal(request.portal_usuario),
    })


@portal_login_required
@requiere_modulo('gei')
def portal_gei_formulario_editar(request, formulario_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    formulario = obtener_formulario_org(formulario_id, org)
    if not formulario:
        return redirect('/portal/gei/formularios/')

    editable = formulario_editable_por_org(formulario, org, portal_usuario=request.portal_usuario)
    puede_editar = puede_editar_config_gei_portal(request.portal_usuario)
    error = None
    ok = False

    if request.method == 'POST' and editable and puede_editar:
        from formulario.models import FlujoPregunta

        pasos = list(formulario.flujo_pasos.order_by('orden'))
        for paso in pasos:
            prefix = f'paso_{paso.pk}_'
            texto = (request.POST.get(prefix + 'pregunta_texto') or '').strip()
            if texto:
                paso.pregunta_texto = texto
            paso.texto_reintento = (request.POST.get(prefix + 'texto_reintento') or '').strip()
            paso.es_opcional = prefix + 'es_opcional' in request.POST
            paso.save(update_fields=['pregunta_texto', 'texto_reintento', 'es_opcional'])
        ok = True
    elif request.method == 'POST' and not editable:
        error = 'No tiene permiso para editar este formulario.'
    elif request.method == 'POST' and not puede_editar:
        error = 'Solo administrador o profesor del portal pueden guardar cambios.'

    pasos = list(formulario.flujo_pasos.order_by('orden'))
    return render(request, 'portal/gei_formulario_editar.html', {
        'org': org,
        'formulario': formulario,
        'pasos': pasos,
        'editable': editable,
        'puede_editar': puede_editar,
        'error': error,
        'ok': ok,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_nat(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    data = analitica_nat(org)
    pqrs = (
        SolicitudSoporte.objects.filter(estudiante__cliente=org)
        .select_related('estudiante')
    )
    pqrs = _filtrar_pqrs_por_tipo_proyecto(pqrs, org).order_by('-fecha_solicitud')[:20]

    return render(request, 'portal/nat.html', {
        'org': org,
        'pqrs_recientes': pqrs,
        **data,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_nat_ops(request):
    from .nat_service import reporte_ops_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    try:
        dias = int(request.GET.get('dias') or 30)
    except (TypeError, ValueError):
        dias = 30
    data = reporte_ops_nat(org, dias=dias)
    return render(request, 'portal/nat_ops.html', {
        'org': org,
        **data,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_nat_ops_export(request):
    from django.http import HttpResponse

    from .nat_service import exportar_ops_nat_excel

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    try:
        dias = int(request.GET.get('dias') or 30)
    except (TypeError, ValueError):
        dias = 30
    buf = exportar_ops_nat_excel(org, dias=dias)
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="nat-ops-{org.pk}-{dias}d.xlsx"'
    return resp


@portal_login_required
@requiere_modulo('nat')
@requiere_portal_admin
def portal_nat_documentos(request):
    return redirect('/portal/biblioteca/')


@portal_login_required
@requiere_modulo('cursos')
def campanas_lista(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    campanas = []
    for c in CampanaUnica.objects.filter(cliente=org).order_by('-fecha_creacion'):
        campanas.append({
            'obj': c,
            'dest_count': destinatarios_efectivos_qs(c).count(),
        })

    return render(request, 'portal/campanas.html', {
        'org': org,
        'campanas': campanas,
        'portal_es_admin': getattr(request, 'portal_es_admin', False),
    })


@portal_login_required
@requiere_modulo('cursos')
def campana_detalle(request, campana_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    campana = get_object_or_404(CampanaUnica, pk=campana_id, cliente=org)
    respuestas = (
        RespuestaCampanaUnica.objects.filter(campana=campana)
        .select_related('estudiante')
        .order_by('-fecha_respuesta')
    )
    resp_si = [r for r in respuestas if r.respuesta == 'si']
    resp_no = [r for r in respuestas if r.respuesta == 'no']
    dest_count = destinatarios_efectivos_qs(campana).count()
    pct_si = round(100 * len(resp_si) / dest_count, 1) if dest_count else 0

    return render(request, 'portal/campana_detalle.html', {
        'org': org,
        'campana': campana,
        'dest_count': dest_count,
        'resp_si': resp_si,
        'resp_no': resp_no,
        'pct_si': pct_si,
        'puede_gestionar': getattr(request, 'portal_es_admin', False),
    })


def _filtros_portal_cursos_grupos(org):
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    grupos = GrupoEstudiantes.objects.filter(cliente=org, activo=True).order_by('nombre')
    return cursos, grupos


@portal_login_required
@requiere_modulo('cursos')
def estudiantes(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    lista = _estudiantes_org(org)
    cursos, grupos = _filtros_portal_cursos_grupos(org)
    return render(request, 'portal/estudiantes.html', {
        'org': org,
        'estudiantes': lista,
        'cursos': cursos,
        'grupos': grupos,
    })


@portal_login_required
@requiere_modulo('cursos')
def estudiante_detalle(request, estudiante_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    estudiante = get_object_or_404(
        Estudiante.objects.select_related('cliente'),
        pk=estudiante_id,
        cliente=org,
    )
    progresos = (
        ProgresoEstudiante.objects.filter(estudiante=estudiante)
        .select_related('curso', 'modulo_actual')
        .order_by('curso__nombre')
    )
    from core.analitica.avance_progreso import mapa_porcentaje_avance

    progreso_ids = list(progresos.values_list('id', flat=True))
    avance_map = mapa_porcentaje_avance(progreso_ids)
    progreso_filas = []
    for p in progresos:
        progreso_filas.append({
            'progreso': p,
            'max_modulo': max_modulo_alcanzado(p),
            'avance_pct': avance_map.get(p.id, 0),
            'estado': (
                'Completado' if p.completado
                else ('En curso' if max_modulo_alcanzado(p) > 0 else 'Sin avance')
            ),
        })
    curso_foco = None
    crudo = request.GET.get('curso') or ''
    if str(crudo).isdigit():
        curso_id = int(crudo)
        if any(item['progreso'].curso_id == curso_id for item in progreso_filas):
            curso_foco = curso_id
            progreso_filas.sort(
                key=lambda item: (item['progreso'].curso_id != curso_id, item['progreso'].curso.nombre),
            )

    pqrs = _filtrar_pqrs_por_tipo_proyecto(
        SolicitudSoporte.objects.filter(estudiante=estudiante),
        org,
    ).order_by('-fecha_solicitud')[:20]

    grupos = estudiante.grupos.filter(cliente=org).order_by('nombre')

    certificados = Certificado.objects.filter(
        estudiante=estudiante,
    ).select_related('curso').order_by('-fecha_emision')[:20]

    gamificacion = None
    try:
        from core.gamificacion.modo import gamificacion_activa
        if gamificacion_activa(org):
            from core.gamificacion.actions import obtener_estadisticas_estudiante
            gamificacion = obtener_estadisticas_estudiante(estudiante)
    except Exception:
        pass

    mensajes_recientes = []
    try:
        from core.models import WhatsappLog
        if estudiante.telefono:
            mensajes_recientes = list(
                WhatsappLog.objects.filter(telefono=estudiante.telefono)
                .order_by('-fecha')[:6]
            )
    except Exception:
        pass

    return render(request, 'portal/estudiante_detalle.html', {
        'org': org,
        'estudiante': estudiante,
        'progreso_filas': progreso_filas,
        'pqrs': pqrs,
        'grupos': grupos,
        'certificados': certificados,
        'gamificacion': gamificacion,
        'mensajes_recientes': mensajes_recientes,
        'curso_foco': curso_foco,
    })


@portal_login_required
@requiere_modulo('cursos')
def exportar_estudiantes_excel(request):
    """Excel plantilla: estudiantes que no alcanzaron el módulo indicado."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso_id_int, grupo_id_int = validar_filtros_export(
        org,
        request.GET.get('curso'),
        request.GET.get('grupo'),
    )
    sin_modulo_raw = request.GET.get('sin_modulo') or request.GET.get('modulo') or ''
    sin_modulo = int(sin_modulo_raw) if str(sin_modulo_raw).isdigit() and int(sin_modulo_raw) > 0 else None

    if not sin_modulo:
        return redirect('/portal/estudiantes/?export_error=modulo')

    filas = filas_reenganche_sin_modulo(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        modulo_objetivo=sin_modulo,
    )
    slug = (org.nombre or 'org')[:30].replace(' ', '_')
    nombre = f'reenganche_sin_modulo_{sin_modulo}_{slug}.xlsx'
    return respuesta_excel_plantilla(filas, nombre_archivo=nombre)


@portal_login_required
@requiere_modulo('cursos')
def exportar_avance_excel(request):
    """Excel con avance detallado de estudiantes (mismos filtros que métricas)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso_id_int, grupo_id_int = validar_filtros_export(
        org,
        request.GET.get('curso'),
        request.GET.get('grupo'),
    )
    desde = request.GET.get('desde') or None
    hasta = request.GET.get('hasta') or None
    filas = detalle_estudiantes_learning(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde,
        hasta=hasta,
        limite=10000,
    )
    slug = (org.nombre or 'org')[:30].replace(' ', '_')
    return respuesta_excel_avance_estudiantes(
        filas,
        nombre_archivo=f'avance_estudiantes_{slug}.xlsx',
    )


@portal_login_required
def portal_reportes(request):
    """Centro de descargas Excel para la organización."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    mods = modulos_portal(org)
    cursos, grupos = _filtros_portal_cursos_grupos(org) if mods.get('cursos') else ([], [])
    gei_filtros = parse_filtros_gei(request, org) if mods.get('gei') else {}

    return render(request, 'portal/reportes.html', {
        'org': org,
        'mods': mods,
        'cursos': cursos,
        'grupos': grupos,
        'gei_filtros': gei_filtros,
        'filtros': {
            'curso': request.GET.get('curso', ''),
            'grupo': request.GET.get('grupo', ''),
            'desde': request.GET.get('desde', ''),
            'hasta': request.GET.get('hasta', ''),
        },
    })


# Catálogo público de eki.com.co/programas, verificado el 30 de octubre de 2026.
PROGRAMAS_FABRICA = (
    {
        'titulo': 'Innovación e IA para nuevos emprendedores',
        'desc': 'Propósito, cliente y una prueba en chiquito, con apoyo de IA.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/emprendimiento-agro-rural',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-innovacion.jpg?v=20261002a',
    },
    {
        'titulo': 'Maquinaria y herramientas',
        'desc': 'Criterio de uso, seguridad y cuándo no conviene comprar.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/maquinaria-herramientas-agro',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-maquinaria.jpg',
    },
    {
        'titulo': 'Gestión de tiempo y productividad personal en el campo',
        'desc': 'Ver en qué se va el día y dejar un ritmo que sí se sostenga.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/comercializacion-ventas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-tiempo.jpg?v=20261002a',
    },
    {
        'titulo': 'Agricultura digital e IA',
        'desc': 'Qué del celular sí sirve en finca y qué es humo.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/agricultura-digital-ia',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-digital.jpg',
    },
    {
        'titulo': 'Introducción a un modelo de negocios rural sostenible',
        'desc': 'Ver el negocio completo: qué ofrece, a quién, qué lo sostiene y qué lo pone en riesgo.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/modelo-negocio-rural-sostenible',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-modelo-sostenible.jpg?v=20261029a',
    },
    {
        'titulo': 'Comercialización y ventas',
        'desc': 'Precio, cliente y canales para vender lo que ya produce con menos dependencia.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/comercializacion-y-ventas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-comercializacion.jpg?v=20261029a',
    },
    {
        'titulo': 'Gestión de costos agropecuarios',
        'desc': 'Saber cuánto cuesta producir y si el cultivo o los animales están dejando.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/gestion-costos-agropecuarios',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
    },
    {
        'titulo': 'Tome las riendas de su dinero',
        'desc': 'La forma de ver hoy cómo se estudia en eki, con la plata de la semana.',
        'tag': 'Demo',
        'url': 'https://www.eki.com.co/programas/tome-las-riendas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
    },
)


@portal_login_required
@requiere_modulo('cursos')
def cursos_lista(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    url_margen = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/calculadora-margen/'
    url_mercado = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/mercado-gtm/'
    url_herramientas = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/'

    from mvp_project.static_safe import static_safe

    return render(request, 'portal/cursos.html', {
        'org': org,
        'programas': PROGRAMAS_FABRICA,
        'url_margen': url_margen,
        'url_mercado': url_mercado,
        'url_herramientas': url_herramientas,
        'img_tool_margen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
        'img_tool_mercado': 'https://www.eki.com.co/assets/programas/prog-ventas.jpg',
        'fab_wheel_url': static_safe('portal/fabrica/smart_skills_wheel.png'),
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_crear_stub(request):
    """Crea un curso vacío y abre Course Engine."""
    org = _portal_org(request)
    pu = getattr(request, 'portal_usuario', None)
    if not org or not pu or pu.rol not in ('admin', 'eki_ops'):
        messages.error(request, 'Sin permiso para crear cursos.')
        return redirect('/portal/cursos/')

    n = Curso.objects.filter(cliente=org).count() + 1
    curso = Curso.objects.create(
        cliente=org,
        nombre=f'Nuevo curso {n}',
        descripcion='Curso creado desde Fábrica de competencias. Completa con Course Engine.',
        activo=True,
        orden=n,
    )
    Modulo.objects.create(
        curso=curso,
        numero=1,
        titulo='Módulo 1',
        descripcion='Primer módulo — edítalo en Course Engine.',
        contenido='',
    )
    messages.success(request, f'Curso «{curso.nombre}» creado. Ábrelo en Course Engine.')
    return redirect(f'/portal/cursos/{curso.id}/course-engine/')


@portal_login_required
def portal_analitica(request):
    """Analítica: uso, habilidades, retención e impacto."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    mods = modulos_portal(org)
    seccion = (request.GET.get('s') or 'uso').strip().lower()
    if seccion == 'exito':
        seccion = 'retencion'
    if seccion not in ('uso', 'habilidades', 'retencion', 'impacto'):
        seccion = 'uso'
    ce_data = None
    if mods.get('cursos'):
        try:
            cursos, _grupos = _filtros_portal_cursos_grupos(org)
            primero = cursos.first()
            ce_data = analitica_retencion_portal(
                org,
                curso_id=primero.pk if primero else None,
            )
        except Exception:
            ce_data = None
    impacto = None
    if seccion == 'impacto':
        from .impacto import impacto_nucleo

        impacto = impacto_nucleo(org)
    uso_ia = uso_ia_por_persona(org) if seccion in ('uso', 'habilidades') else None
    metricas = metricas_cursos(org)
    return render(request, 'portal/analitica.html', {
        'org': org,
        'mods': mods,
        'uso': uso_plataforma(org),
        'cursos_total': metricas['total'],
        'cursos_segundo': metricas['segundo_curso'],
        'cursos_destacados': metricas['destacados'],
        'cursos_nota': metricas['nota_cierre'],
        'ranking': ranking_portal(org),
        'ce_data': ce_data,
        'impacto': impacto,
        'uso_ia': uso_ia,
        'seccion': seccion,
    })



@portal_login_required
def portal_analitica_nps(request):
    """Listado de notas 1–10 al cerrar curso (misma base que el NPS del portal)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    from core.models import NotaCierreCurso

    # Incluye inactivos: un 10 al cerrar no debe desaparecer del listado.
    notas = (
        NotaCierreCurso.objects.filter(estudiante__cliente=org)
        .select_related('estudiante', 'curso')
        .order_by('-fecha', 'estudiante__nombre')
    )
    metricas = metricas_cursos(org)
    return render(request, 'portal/analitica_nps.html', {
        'org': org,
        'notas': notas,
        'cursos_nota': metricas['nota_cierre'],
    })

@portal_login_required
def portal_analitica_cursos(request):
    """Analítica → métricas por curso, agrupadas por línea de WhatsApp."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/analitica_cursos.html', {
        'org': org,
        'metricas': metricas_cursos(org),
    })


@portal_login_required
def portal_analitica_curso_inscritos(request, curso_id):
    """Aceptantes de un curso. Los nombres no viajan en la tabla de métricas."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    curso = curso_de_la_org(org, curso_id)
    if curso is None:
        raise Http404
    lista = inscritos_curso(
        org,
        curso,
        q=request.GET.get('q') or '',
        page=request.GET.get('page') or 1,
    )
    return render(request, 'portal/analitica_curso_inscritos.html', {
        'org': org,
        'curso': curso,
        'lista': lista,
    })


@portal_login_required
def portal_soporte_hub(request):
    """Hub Soporte — Feedback + PQRS (FAQ / Conocimiento IA ocultos del menú)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/soporte_hub.html', {
        'org': org,
        'pendientes_count': getattr(request, 'pendientes_count', 0),
    })


@portal_login_required
def portal_configuracion(request):
    """Hub Configuración — perfil, usuarios, suscripción."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/configuracion.html', {
        'org': org,
        'portal_es_admin': getattr(request, 'portal_es_admin', False)
            or getattr(getattr(request, 'portal_usuario', None), 'rol', '') == 'admin',
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_flujo(request, curso_id: int):
    """Estructura del curso: solo módulos (sin quién llegó a cada uno)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso = scoped_to_org(Curso.objects.all(), org).filter(pk=curso_id, activo=True).first()
    if not curso:
        raise Http404

    modulos = list(
        Modulo.objects.filter(curso=curso)
        .annotate(pasos_count=Count('pasos', distinct=True))
        .order_by('numero', 'id')
    )
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    puede_editar = getattr(getattr(request, 'portal_usuario', None), 'rol', '') in (
        'admin', 'eki_ops',
    )
    return render(request, 'portal/curso_flujo.html', {
        'org': org,
        'cursos': cursos,
        'curso': curso,
        'modulos': modulos,
        'puede_editar': puede_editar,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_agregar_modulo(request, curso_id: int):
    """Crea un módulo vacío al final del curso (admin / eki_ops)."""
    if request.method != 'POST':
        return redirect(f'/portal/cursos/{curso_id}/flujo/')

    org = _portal_org(request)
    pu = getattr(request, 'portal_usuario', None)
    if not org or not pu or pu.rol not in ('admin', 'eki_ops'):
        messages.error(request, 'Sin permiso para agregar módulos.')
        return redirect('/portal/cursos/')

    curso = scoped_to_org(Curso.objects.all(), org).filter(pk=curso_id).first()
    if not curso:
        raise Http404

    ultimo = Modulo.objects.filter(curso=curso).order_by('-numero').first()
    siguiente = int(ultimo.numero) + 1 if ultimo else 1
    nuevo = Modulo.objects.create(
        curso=curso,
        numero=siguiente,
        titulo=f'Nuevo módulo {siguiente}',
        descripcion='',
        contenido='',
        modo_entrega=Modulo.MODO_ENTREGA_PASOS,
        publicado_wa=False,
    )
    from core.admin.cursos import sembrar_plantilla_modulo

    sembrar_plantilla_modulo(nuevo)
    messages.success(
        request,
        f'Módulo {siguiente} creado como borrador. eki lo arma y publica en el admin; '
        'no llega a WhatsApp hasta revisión.',
    )
    return redirect(f'/portal/cursos/{curso.id}/flujo/')


@portal_login_required
@requiere_modulo('cursos')
def portal_certificados(request):
    """Listado de certificados emitidos por la organización (+ export CSV)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso_id_raw = request.GET.get('curso') or ''
    curso_id = int(curso_id_raw) if str(curso_id_raw).isdigit() else None
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    if curso_id and not cursos.filter(pk=curso_id).exists():
        curso_id = None

    qs = (
        Certificado.objects.filter(estudiante__cliente=org)
        .select_related('estudiante', 'curso')
        .order_by('-fecha_emision', '-id')
    )
    if curso_id:
        qs = qs.filter(curso_id=curso_id)

    if (request.GET.get('export') or '').lower() == 'csv':
        import csv
        from django.http import HttpResponse

        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="certificados_portal.csv"'
        response.write('\ufeff')  # BOM Excel
        writer = csv.writer(response)
        writer.writerow([
            'estudiante', 'cedula', 'curso', 'codigo', 'emitido', 'anulado',
            'fecha_emision', 'calificacion', 'mencion', 'organizacion',
            'hash_sha256', 'url_verificacion', 'url_descarga',
        ])
        for cert in qs.filter(emitido=True)[:5000]:
            writer.writerow([
                cert.estudiante.nombre,
                cert.estudiante.cedula or '',
                cert.curso.nombre if cert.curso else '',
                cert.codigo_verificacion,
                'si' if cert.emitido else 'no',
                'si' if getattr(cert, 'anulado', False) else 'no',
                cert.fecha_emision.strftime('%Y-%m-%d %H:%M') if cert.fecha_emision else '',
                float(cert.calificacion_final) if cert.calificacion_final is not None else '',
                cert.obtener_mencion() or '',
                (cert.organizacion_emisora or org.nombre or ''),
                getattr(cert, 'hash_sha256', '') or '',
                cert.obtener_url_verificacion(),
                request.build_absolute_uri(
                    f'/descargar-certificado/{cert.codigo_verificacion}/'
                ),
            ])
        return response

    total_emitidos = qs.filter(emitido=True).count()
    return render(request, 'portal/certificados.html', {
        'org': org,
        'cursos': cursos,
        'certificados': qs[:500],
        'total_emitidos': total_emitidos,
        'filtro_curso': curso_id,
    })


@portal_login_required
@requiere_modulo('cursos')
def metricas_empresa(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    puede_configurar = request.portal_usuario.rol == 'admin'

    curso_id = request.GET.get('curso') or None
    grupo_id = request.GET.get('grupo') or None
    desde = request.GET.get('desde') or None
    hasta = request.GET.get('hasta') or None
    modulo_hasta = request.GET.get('modulo_hasta') or None

    cursos, grupos = _filtros_portal_cursos_grupos(org)

    curso_id_int = int(curso_id) if curso_id and str(curso_id).isdigit() else None
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    modulo_hasta_int = int(modulo_hasta) if modulo_hasta and str(modulo_hasta).isdigit() else None

    # Nunca permite que el cliente consulte métricas de otra organización.
    if curso_id_int and not cursos.filter(pk=curso_id_int).exists():
        curso_id_int = None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None

    metas_guardadas = False
    metas_error_lectura = None
    if request.method == 'POST' and not puede_configurar:
        metas_error_lectura = 'Su rol es de solo lectura. No puede modificar metas.'
    elif request.method == 'POST' and puede_configurar:
        meta, _created = MetaMetricaEmpresa.objects.get_or_create(
            cliente=org,
            curso=None,
        )
        for field_name in (
            'meta_finalizacion_porcentaje',
            'meta_inicio_porcentaje',
            'meta_max_no_iniciados_porcentaje',
            'meta_min_lectura_mensajes_porcentaje',
            'verde_desde',
            'amarillo_desde',
        ):
            raw_value = request.POST.get(field_name)
            if raw_value not in (None, ''):
                setattr(meta, field_name, raw_value)
        meta.activa = True
        meta.save()
        metas_guardadas = True

    metricas = calcular_metricas_empresa(
        cliente_id=org.pk,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde,
        hasta=hasta,
        modulo_hasta_numero=modulo_hasta_int,
    )
    resumen = metricas.get('resumen', {})
    meta_config, _created = MetaMetricaEmpresa.objects.get_or_create(
        cliente=org,
        curso=None,
    )

    ejecutivo = resumen_ejecutivo_portal(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde,
        hasta=hasta,
    )
    estudiantes_detalle = detalle_estudiantes_learning(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde,
        hasta=hasta,
    )
    cursos_prog = ejecutivo.get('progreso_por_curso') or []
    dist_mods = metricas.get('distribucion_modulos') or []
    ejecutivo_chart_json = {
        'mensajes_labels': json.dumps(ejecutivo['chart_mensajes_labels'], ensure_ascii=False),
        'mensajes_values': json.dumps(ejecutivo['chart_mensajes_values']),
        'cursos_labels': json.dumps([c.get('nombre', '')[:28] for c in cursos_prog], ensure_ascii=False),
        'cursos_inscritos': json.dumps([int(c.get('total_estudiantes') or 0) for c in cursos_prog]),
        'cursos_completados': json.dumps([int(c.get('completados') or 0) for c in cursos_prog]),
        'learning_labels': json.dumps(['Finalizados', 'En curso', 'No iniciados'], ensure_ascii=False),
        'learning_values': json.dumps([
            int(resumen.get('finalizados') or 0),
            int(resumen.get('en_curso') or 0),
            int(resumen.get('no_iniciados') or 0),
        ]),
        'modulos_labels': json.dumps([d.get('etiqueta', '') for d in dist_mods], ensure_ascii=False),
        'modulos_values': json.dumps([int(d.get('estudiantes') or 0) for d in dist_mods]),
    }

    return render(request, 'portal/metricas_empresa.html', {
        'org': org,
        'metricas': metricas,
        'resumen': resumen,
        'semaforos': metricas.get('semaforos', {}),
        'progreso_estudiantes': metricas.get('progreso_estudiantes', [])[:100],
        'estudiantes_detalle': estudiantes_detalle,
        'ejecutivo': ejecutivo,
        'ejecutivo_chart_json': ejecutivo_chart_json,
        'grupo_seleccionado': grupos.filter(pk=grupo_id_int).first() if grupo_id_int else None,
        'curso_seleccionado': cursos.filter(pk=curso_id_int).first() if curso_id_int else None,
        'distribucion_modulos': metricas.get('distribucion_modulos', []),
        'cursos': cursos,
        'grupos': grupos,
        'metas': metricas.get('metas', {}),
        'meta_config': meta_config,
        'metas_guardadas': metas_guardadas,
        'metas_error_lectura': metas_error_lectura,
        'puede_configurar': puede_configurar,
        'filtros': {
            'curso': curso_id_int,
            'grupo': grupo_id_int,
            'desde': desde or '',
            'hasta': hasta or '',
            'modulo_hasta': modulo_hasta or '',
        },
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_retencion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    cursos, grupos = _filtros_portal_cursos_grupos(org)
    curso_id_int = _curso_filtro_portal(request, org, cursos)
    # Primera visita: precargar un curso para que el embudo muestre módulos.
    if curso_id_int is None and 'curso' not in request.GET:
        primero = cursos.first()
        if primero:
            curso_id_int = primero.pk
    grupo_id = request.GET.get('grupo') or None
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None

    desde = request.GET.get('desde') or ''
    hasta = request.GET.get('hasta') or ''

    data = analitica_retencion_portal(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde or None,
        hasta=hasta or None,
    )

    return render(request, 'portal/retencion.html', {
        'org': org,
        'data': data,
        'cursos': cursos,
        'grupos': grupos,
        'filtros': {
            'curso_id': curso_id_int,
            'grupo_id': grupo_id_int,
            'desde': desde,
            'hasta': hasta,
        },
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_retencion_agente(request):
    """Agente de retención (Centro de Éxito). No es Nat."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST requerido'}, status=405)

    org = _portal_org(request)
    if not org:
        return JsonResponse({'error': 'no auth'}, status=401)

    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        body = {}
    pregunta = (body.get('pregunta') or request.POST.get('pregunta') or '').strip()

    cursos, grupos = _filtros_portal_cursos_grupos(org)
    curso_id = body.get('curso') or request.GET.get('curso')
    curso_id_int = int(curso_id) if curso_id and str(curso_id).isdigit() else None
    if curso_id_int and not cursos.filter(pk=curso_id_int).exists():
        curso_id_int = None
    grupo_id = body.get('grupo') or request.GET.get('grupo')
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None

    data = analitica_retencion_portal(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=(body.get('desde') or None),
        hasta=(body.get('hasta') or None),
    )
    out = responder_agente_retencion(pregunta, data)
    return JsonResponse(out)


def _curso_filtro_portal(request, org, cursos):
    curso_id = request.GET.get('curso') or None
    curso_id_int = int(curso_id) if curso_id and str(curso_id).isdigit() else None
    if curso_id_int and not cursos.filter(pk=curso_id_int).exists():
        curso_id_int = None
    return curso_id_int


@portal_login_required
@requiere_modulo('cursos')
def portal_gamificacion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from core.gamificacion import Badge, BadgeEstudiante
    from core.gamificacion.modo import gamificacion_activa, get_modo_gamificacion, modo_usa_calificacion

    from .tenancy import filtros_curso_grupo_org

    curso_raw = request.GET.get('curso')
    curso_id_int, _ = filtros_curso_grupo_org(org, curso_raw, None)
    curso_sel = (
        Curso.objects.filter(pk=curso_id_int, cliente=org).first()
        if curso_id_int
        else None
    )

    ranking_data = ranking_portal(org, curso_id=curso_id_int, limite=30)
    modo = get_modo_gamificacion(org)

    medallas_catalogo = []
    if gamificacion_activa(org):
        badges = list(Badge.objects.filter(activo=True).order_by('nombre')[:24])
        counts = {
            row['badge_id']: row['c']
            for row in BadgeEstudiante.objects.filter(
                estudiante__cliente=org,
                badge_id__in=[b.id for b in badges],
            ).values('badge_id').annotate(c=Count('id'))
        }
        for b in badges:
            medallas_catalogo.append({
                'badge': b,
                'otorgadas': counts.get(b.id, 0),
            })

    return render(request, 'portal/gamificacion.html', {
        'org': org,
        'gamificacion_activa': gamificacion_activa(org),
        'modo_label': ranking_data.get('modo_label', ''),
        'es_calificacion': modo_usa_calificacion(org),
        'ranking': ranking_data.get('ranking', []),
        'columna_valor': ranking_data.get('columna_valor', ''),
        'cursos': Curso.objects.filter(cliente=org, activo=True).order_by('nombre'),
        'filtro_curso': curso_id_int,
        'curso_seleccionado': curso_sel,
        'medallas_catalogo': medallas_catalogo,
        'modo': modo,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_conversaciones(request):
    """Historial WhatsApp de los participantes de la organización."""
    from core.analitica.conversaciones_service import construir_contexto_inbox
    from django.contrib import messages

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_responder = request.portal_usuario.rol == 'admin'

    if request.method == 'POST' and puede_responder:
        estudiante_raw = request.POST.get('estudiante_id', '').strip()
        telefono = request.POST.get('telefono', '').strip()
        texto = request.POST.get('mensaje', '').strip()
        est = None
        if estudiante_raw.isdigit():
            est = Estudiante.objects.filter(pk=int(estudiante_raw), cliente=org, activo=True).first()
        if est:
            telefono = est.telefono
        if texto and telefono:
            if enviar_whatsapp_respuesta(telefono, texto):
                messages.success(request, 'Mensaje enviado por WhatsApp.')
            else:
                messages.error(request, 'No se pudo enviar el mensaje. Verifique ventana 24 h o plantilla.')
        redirect_url = '/portal/conversaciones/'
        if est:
            redirect_url += f'?estudiante={est.pk}'
        elif telefono:
            redirect_url += f'?telefono={limpiar_numero_whatsapp(telefono)}'
        return redirect(redirect_url)

    estudiante_raw = (request.GET.get('estudiante') or '').strip()
    estudiante_id = int(estudiante_raw) if estudiante_raw.isdigit() else None
    page_raw = (request.GET.get('page') or '1').strip()
    page = int(page_raw) if page_raw.isdigit() else 1

    context = construir_contexto_inbox(
        estudiante_id=estudiante_id,
        telefono=(request.GET.get('telefono') or '').strip() or None,
        page=page,
        org_fijo=org,
    )
    context.update({
        'org': org,
        'inbox_base_url': '/portal/conversaciones/',
        'inbox_volver_url': '/portal/dashboard/',
        'inbox_volver_label': 'Dashboard',
        'inbox_modo': 'portal',
        'inbox_allow_reply': puede_responder,
    })
    return render(request, 'portal/conversaciones.html', context)


@portal_login_required
@requiere_modulo('cursos')
def portal_timeline(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/timeline.html', {
        'org': org,
        'eventos': timeline_organizacion(org, limite=50),
    })


@portal_login_required
@requiere_portal_admin
def portal_usuarios(request):
    """Solo consulta: eki aprovisiona cupos/usuarios desde Django admin."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from .provision import cupos_restantes, cupos_totales, cupos_usados

    usuarios = PortalUsuario.objects.filter(organizacion=org).select_related('user').order_by('user__username')
    return render(request, 'portal/usuarios.html', {
        'org': org,
        'usuarios': usuarios,
        'cupos_usados': cupos_usados(org),
        'cupos_totales': cupos_totales(org),
        'cupos_restantes': cupos_restantes(org),
    })


@portal_login_required
@requiere_modulo('empleabilidad')
def portal_empleabilidad(request):
    """KPIs de exploración territorial: retención, misiones y oportunidades georef."""
    from .empleabilidad_metricas import resumen_empleabilidad_portal

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    resumen = resumen_empleabilidad_portal(org)
    return render(request, 'portal/empleabilidad.html', {
        'org': org,
        'resumen': resumen,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura(request):
    """Diversidad territorial: departamentos y municipios del curso."""
    from .cobertura_geo import resumen_cobertura_geografica

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    resumen = resumen_cobertura_geografica(org, None)
    chart_labels = json.dumps(
        [d['departamento'] for d in resumen['por_departamento'][:12]],
        ensure_ascii=False,
    )
    chart_values = json.dumps([d['cantidad'] for d in resumen['por_departamento'][:12]])

    return render(request, 'portal/cobertura.html', {
        'org': org,
        'resumen': resumen,
        'cursos': cursos,
        'chart_labels': chart_labels,
        'chart_values': chart_values,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_api(request):
    """JSON para mapa Leaflet (fase 2: lat/lng por catálogo municipios)."""
    from .cobertura_geo import resumen_cobertura_geografica

    org = _portal_org(request)
    if not org:
        return JsonResponse({'error': 'no auth'}, status=401)

    data = resumen_cobertura_geografica(org, None)
    return JsonResponse(data)


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_geojson(request):
    """GeoJSON departamentos Colombia (DANE, estático en el repo)."""
    from .geo_catalogo import ruta_geojson_departamentos

    path = ruta_geojson_departamentos()
    if not path.is_file():
        return JsonResponse({'error': 'geojson no disponible'}, status=404)
    return FileResponse(path.open('rb'), content_type='application/geo+json')


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_municipios_geojson(request):
    """GeoJSON municipios simplificado (coroplético portal)."""
    from .geo_catalogo import ruta_geojson_municipios

    path = ruta_geojson_municipios()
    if not path.is_file():
        return JsonResponse({'error': 'geojson municipios no disponible'}, status=404)
    return FileResponse(path.open('rb'), content_type='application/geo+json')


def suscripcion_vencida(request):
    whatsapp_soporte = limpiar_numero_whatsapp(
        getattr(settings, 'TWILIO_WHATSAPP_NUMBER', '')
        or getattr(settings, 'TWILIO_PHONE_NUMBER', '')
    )
    return render(request, 'portal/suscripcion_vencida.html', {
        'whatsapp_soporte': whatsapp_soporte,
    })


@portal_login_required
def portal_suscripcion(request):
    """Estado de suscripción, vencimiento y cupos (producto cerrado)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    from .provision import cupos_restantes, cupos_totales, cupos_usados
    from datetime import date

    hoy = date.today()
    fin = org.fecha_fin_suscripcion
    dias = None
    if fin:
        dias = (fin - hoy).days
    whatsapp_soporte = limpiar_numero_whatsapp(
        getattr(settings, 'PORTAL_WHATSAPP_SOPORTE', '')
        or getattr(settings, 'TWILIO_PHONE_NUMBER', '')
        or '573103844274'
    )
    media_ops = None
    try:
        from core.curso.media_entrega import metricas_media_cliente
        media_ops = metricas_media_cliente(org, dias=30)
    except Exception:
        media_ops = None

    return render(request, 'portal/suscripcion.html', {
        'org': org,
        'suscripcion_activa': org.suscripcion_activa,
        'fecha_inicio': org.fecha_inicio_suscripcion,
        'fecha_fin': fin,
        'dias_restantes': dias,
        'cupos_usados': cupos_usados(org),
        'cupos_totales': cupos_totales(org),
        'cupos_restantes': cupos_restantes(org),
        'whatsapp_soporte': whatsapp_soporte,
        'media_ops': media_ops,
    })


@portal_login_required
def pqrs_lista(request):
    from datetime import timedelta

    from django.db.models import Case, IntegerField, Value, When
    from django.utils import timezone

    from portal.dashboard_ops import PQRS_URGENTE_HORAS

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    ahora = timezone.now()
    umbral_urgente = ahora - timedelta(hours=PQRS_URGENTE_HORAS)

    pqrs = SolicitudSoporte.objects.filter(
        estudiante__cliente=org,
    ).select_related('estudiante')
    pqrs = _filtrar_pqrs_por_tipo_proyecto(pqrs, org)

    estado = request.GET.get('estado', '')
    if estado == 'urgente':
        pqrs = pqrs.filter(estado='pendiente', fecha_solicitud__lte=umbral_urgente)
    elif estado:
        pqrs = pqrs.filter(estado=estado)

    # Next best action: pendientes/en atención primero; dentro, los más viejos primero.
    pqrs = pqrs.annotate(
        _prio=Case(
            When(estado='pendiente', then=Value(0)),
            When(estado='en_atencion', then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        ),
    ).order_by('_prio', 'fecha_solicitud')

    filas = []
    for item in pqrs[:200]:
        delta = ahora - item.fecha_solicitud if item.fecha_solicitud else timedelta(0)
        horas = max(0, int(delta.total_seconds() // 3600))
        es_urgente = (
            item.estado == 'pendiente'
            and item.fecha_solicitud is not None
            and item.fecha_solicitud <= umbral_urgente
        )
        filas.append({
            'item': item,
            'horas_espera': horas,
            'es_urgente': es_urgente,
        })

    base_pend = _filtrar_pqrs_por_tipo_proyecto(
        SolicitudSoporte.objects.filter(estudiante__cliente=org, estado='pendiente'),
        org,
    )
    total_pendientes = base_pend.count()
    total_urgentes = base_pend.filter(fecha_solicitud__lte=umbral_urgente).count()

    return render(request, 'portal/pqrs_lista.html', {
        'org': org,
        'pqrs_filas': filas,
        'estado_filtro': estado,
        'total_pendientes': total_pendientes,
        'total_urgentes': total_urgentes,
        'pqrs_urgente_horas': PQRS_URGENTE_HORAS,
    })


@portal_login_required
def pqrs_detalle(request, pqrs_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    base_queryset = _filtrar_pqrs_por_tipo_proyecto(
        SolicitudSoporte.objects.filter(estudiante__cliente=org),
        org,
    )
    pqrs = get_object_or_404(
        base_queryset.select_related('estudiante', 'respondido_por'),
        id=pqrs_id,
    )
    puede_responder = request.portal_usuario.rol == 'admin'
    error_envio = None

    if request.method == 'POST' and puede_responder and pqrs.estado not in ('resuelta', 'cerrada'):
        respuesta = request.POST.get('respuesta', '').strip()
        if respuesta:
            from core.agentes.pqrs_respuesta import aplicar_respuesta_pqrs

            ok, error_envio = aplicar_respuesta_pqrs(
                pqrs,
                respuesta,
                request.portal_usuario.user,
            )
            if ok:
                return redirect('/portal/pqrs/')
            if not error_envio:
                error_envio = 'No pudimos enviar la respuesta por WhatsApp. Intenta nuevamente.'

    return render(request, 'portal/pqrs_detalle.html', {
        'org': org,
        'pqrs': pqrs,
        'puede_responder': puede_responder,
        'error_envio': error_envio,
    })


@portal_login_required
def faq_organizacion_lista(request):
    """FAQ institucionales del cliente para el agente PQRS (no contenido del curso)."""
    from core.models import FaqOrganizacion

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_editar = request.portal_usuario.rol == 'admin'
    faqs = FaqOrganizacion.objects.filter(cliente=org).order_by('orden', 'pregunta')

    if request.method == 'POST' and puede_editar:
        accion = (request.POST.get('accion') or '').strip()
        if accion == 'crear':
            pregunta = (request.POST.get('pregunta') or '').strip()[:300]
            respuesta = (request.POST.get('respuesta') or '').strip()
            claves = (request.POST.get('palabras_clave') or '').strip()[:400]
            if pregunta and respuesta:
                FaqOrganizacion.objects.create(
                    cliente=org,
                    pregunta=pregunta,
                    respuesta=respuesta,
                    palabras_clave=claves,
                )
                messages.success(request, 'FAQ guardada. El agente PQRS ya puede usarla.')
            else:
                messages.error(request, 'Indique pregunta y respuesta.')
        elif accion == 'toggle':
            faq = get_object_or_404(FaqOrganizacion, pk=request.POST.get('faq_id'), cliente=org)
            faq.activo = not faq.activo
            faq.save(update_fields=['activo', 'fecha_actualizacion'])
            messages.success(request, 'FAQ actualizada.')
        elif accion == 'eliminar':
            faq = get_object_or_404(FaqOrganizacion, pk=request.POST.get('faq_id'), cliente=org)
            faq.delete()
            messages.success(request, 'FAQ eliminada.')
        return redirect('portal_faq_organizacion')

    return render(request, 'portal/faq_organizacion.html', {
        'org': org,
        'faqs': faqs,
        'puede_editar': puede_editar,
        'contacto_preview': org.contacto_soporte_texto
        or 'Complete contacto/email/WhatsApp en Perfil de empresa.',
    })


@portal_login_required
def perfil_organizacion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_editar = request.portal_usuario.rol == 'admin'
    mensaje_ok = None
    mensaje_error = None

    if request.method == 'POST' and puede_editar:
        from .utils import guardar_logo_organizacion, guardar_wallpaper_aula

        org.portal_subtitulo = (request.POST.get('portal_subtitulo') or '').strip()[:200]
        logo_url_manual = (request.POST.get('logo_url') or '').strip()
        wallpaper_url_manual = (request.POST.get('wallpaper_aula_url') or '').strip()
        archivo = request.FILES.get('logo_archivo')
        wallpaper_archivo = request.FILES.get('wallpaper_archivo')
        quitar_wallpaper = (request.POST.get('quitar_wallpaper') or '').strip() == '1'

        update_fields = ['logo_url', 'portal_subtitulo', 'wallpaper_aula_url']
        try:
            if archivo:
                org.logo_url = guardar_logo_organizacion(archivo, org.pk)
            elif logo_url_manual:
                org.logo_url = logo_url_manual
            if quitar_wallpaper:
                org.wallpaper_aula_url = ''
            elif wallpaper_archivo:
                org.wallpaper_aula_url = guardar_wallpaper_aula(wallpaper_archivo, org.pk)
            elif wallpaper_url_manual:
                org.wallpaper_aula_url = wallpaper_url_manual
            org.save(update_fields=update_fields)
            mensaje_ok = 'Perfil de la organización actualizado.'
        except ValueError as exc:
            mensaje_error = str(exc)
        except Exception:
            mensaje_error = 'No se pudo guardar el branding. Intente de nuevo o use una URL.'

    elif request.method == 'POST' and not puede_editar:
        mensaje_error = 'Solo los administradores del portal pueden editar el perfil.'

    from .branding import branding_portal_completo, pasos_branding

    return render(request, 'portal/perfil.html', {
        'org': org,
        'puede_editar': puede_editar,
        'mensaje_ok': mensaje_ok,
        'mensaje_error': mensaje_error,
        'branding_completo': branding_portal_completo(org),
        'branding_pasos': pasos_branding(org),
    })


@portal_login_required
def portal_feedback(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    ok = False
    if request.method == 'POST':
        mensaje = (request.POST.get('mensaje') or '').strip()
        categoria = request.POST.get('categoria') or 'mejora'
        if mensaje:
            PortalFeedback.objects.create(
                organizacion=org,
                usuario=request.portal_usuario.user,
                categoria=categoria,
                mensaje=mensaje,
            )
            return redirect('/portal/feedback/?enviado=1')
    if request.GET.get('enviado'):
        ok = True

    return render(request, 'portal/feedback.html', {
        'org': org,
        'ok': ok,
        'categorias': PortalFeedback.CATEGORIA_CHOICES,
    })


@portal_login_required
def portal_conocimiento(request):
    """RAG y preguntas ejemplo IA del curso (facilitadora — no Nat)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    if not _modulo_facilitador_ia(org):
        return redirect('/portal/dashboard/')

    mods = modulos_portal(org)
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('nombre')
    es_admin = request.portal_usuario.rol == 'admin'
    error = None
    ok = False

    curso_sel = None
    curso_raw = request.POST.get('curso_preguntas') or request.GET.get('curso') or ''
    if str(curso_raw).isdigit():
        curso_sel = cursos.filter(pk=int(curso_raw)).first()
    if not curso_sel and cursos.exists():
        curso_sel = cursos.first()

    if request.method == 'POST':
        accion = request.POST.get('accion') or ''
        if accion == 'rag' and mods['cursos']:
            curso_id = request.POST.get('curso') or ''
            curso = None
            if str(curso_id).isdigit():
                curso = cursos.filter(pk=int(curso_id)).first()
            nombre = (request.POST.get('nombre') or '').strip()
            archivo = request.FILES.get('archivo')
            if curso and nombre and archivo:
                try:
                    crear_documento_curso(
                        curso,
                        nombre=nombre,
                        tipo=request.POST.get('tipo') or 'contenido',
                        archivo=archivo,
                        descripcion=(request.POST.get('descripcion') or '').strip(),
                        subido_por=request.portal_usuario.user,
                    )
                    ok = True
                except ValueError as exc:
                    error = str(exc)
            else:
                error = 'Seleccione curso, nombre y archivo.'
        elif accion == 'preguntas_ia' and mods['cursos']:
            if not es_admin:
                error = 'Solo administradores del portal pueden editar las preguntas ejemplo.'
            else:
                curso_id = request.POST.get('curso_preguntas') or ''
                curso = None
                if str(curso_id).isdigit():
                    curso = cursos.filter(pk=int(curso_id)).first()
                if curso:
                    curso.preguntas_ejemplo_ia = (request.POST.get('preguntas_ejemplo_ia') or '').strip()
                    curso.save(update_fields=['preguntas_ejemplo_ia'])
                    curso_sel = curso
                    ok = True
                else:
                    error = 'Seleccione un curso válido.'

    documentos = listar_documentos_curso_org(org) if mods['cursos'] else []

    return render(request, 'portal/conocimiento.html', {
        'org': org,
        'mods': mods,
        'cursos': cursos,
        'curso_sel': curso_sel,
        'es_admin': es_admin,
        'documentos': documentos,
        'tipos_documento': [
            ('contenido', 'Contenido del curso'),
            ('manual', 'Manual'),
            ('faq', 'Preguntas frecuentes'),
            ('guia', 'Guía práctica'),
            ('normativa', 'Normativa'),
        ],
        'error': error,
        'ok': ok,
    })


@portal_login_required
@requiere_modulo('gei')
def portal_gei_parametros(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    es_admin = puede_editar_config_gei_portal(request.portal_usuario)
    ok = False
    error = None

    if request.method == 'POST' and es_admin:
        from formulario.calculadora import FACTORES

        overrides = dict(org.gei_factores_json or {})
        for key in FACTORES:
            raw = (request.POST.get(f'factor_{key}') or '').strip()
            if raw == '':
                overrides.pop(key, None)
                continue
            try:
                overrides[key] = float(raw.replace(',', '.'))
            except ValueError:
                error = f'Valor inválido para {key}.'
                break
        if not error:
            org.gei_factores_json = overrides
            org.save(update_fields=['gei_factores_json'])
            ok = True

    return render(request, 'portal/gei_parametros.html', {
        'org': org,
        'filas': filas_factores_portal(org),
        'es_admin': es_admin,
        'ok': ok,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca(request):
    from core.agentes.biblioteca_nat_service import listar_biblioteca
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    categoria = (request.GET.get('categoria') or '').strip()
    cultivo = (request.GET.get('cultivo') or '').strip()
    q = (request.GET.get('q') or '').strip()
    items = listar_biblioteca(org, categoria=categoria, cultivo=cultivo, q=q)
    bib_flash = request.session.pop('bib_flash', None)

    return render(request, 'portal/biblioteca.html', {
        'org': org,
        'items': items,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'filtro_categoria': categoria,
        'filtro_cultivo': cultivo,
        'filtro_q': q,
        'total': items.count(),
        'bib_flash': bib_flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_crear(request):
    from core.agentes.biblioteca_nat_service import crear_desde_formulario
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    ok = False
    if request.method == 'POST':
        try:
            crear_desde_formulario(
                org,
                request.POST,
                archivo=request.FILES.get('archivo'),
                user=request.portal_usuario.user,
            )
            ok = True
            return redirect('/portal/biblioteca/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/biblioteca_form.html', {
        'org': org,
        'item': None,
        'error': error,
        'ok': ok,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'formatos': BibliotecaConocimiento.FORMATO_CHOICES,
        'niveles': BibliotecaConocimiento.NIVEL_CHOICES,
        'fuentes': BibliotecaConocimiento.FUENTE_CHOICES,
        'estados_pub': BibliotecaConocimiento.ESTADO_PUBLICACION_CHOICES,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_editar(request, item_id: int):
    from core.agentes.biblioteca_nat_service import actualizar_item
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(BibliotecaConocimiento, pk=item_id, cliente=org)
    error = None

    if request.method == 'POST':
        try:
            actualizar_item(item, request.POST, archivo=request.FILES.get('archivo'))
            return redirect('/portal/biblioteca/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/biblioteca_form.html', {
        'org': org,
        'item': item,
        'error': error,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'formatos': BibliotecaConocimiento.FORMATO_CHOICES,
        'niveles': BibliotecaConocimiento.NIVEL_CHOICES,
        'fuentes': BibliotecaConocimiento.FUENTE_CHOICES,
        'estados_pub': BibliotecaConocimiento.ESTADO_PUBLICACION_CHOICES,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_reindexar(request, item_id: int):
    from core.agentes.biblioteca_nat_service import reindexar_item
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(BibliotecaConocimiento, pk=item_id, cliente=org)
    if request.method == 'POST':
        reindexar_item(item)
        request.session['bib_flash'] = (
            f'«{item.titulo}» en cola de indexación. Actualice la lista en 1–3 min.'
        )
    return redirect('/portal/biblioteca/')


@portal_login_required
@requiere_modulo('nat')
@requiere_portal_admin
def portal_biblioteca_reindexar_todo(request):
    from core.agentes.biblioteca_nat_service import reindexar_publicados

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    if request.method == 'POST':
        encolados = reindexar_publicados(org)
        request.session['bib_flash'] = (
            f'Reindexación en cola: {encolados} documento(s). '
            'Procesamiento en segundo plano (puede tardar varios minutos).'
        )
    return redirect('/portal/biblioteca/')


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_subida_masiva(request):
    from core.agentes.biblioteca_nat_service import crear_masivo_desde_archivos
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        archivos = request.FILES.getlist('archivos')
        if not archivos:
            error = 'Seleccione al menos un archivo PDF.'
        elif len(archivos) > 50:
            error = 'Máximo 50 archivos por carga. Divida en tandas.'
        else:
            ok, err = crear_masivo_desde_archivos(
                org,
                archivos,
                user=request.portal_usuario.user,
                categoria=(request.POST.get('categoria') or 'general').strip(),
                cultivo=(request.POST.get('cultivo') or '').strip(),
            )
            request.session['bib_flash'] = (
                f'Subida masiva: {ok} documento(s) en cola de indexación'
                + (f', {err} rechazados.' if err else '. Indexación en segundo plano (1–5 min).')
            )
            return redirect('/portal/biblioteca/')

    return render(request, 'portal/biblioteca_masiva.html', {
        'org': org,
        'error': error,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
    })


# ── Catálogo de recomendaciones + lista de precios (Nat) ───────────────────


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo(request):
    from .nat_catalogo_service import listar_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    q = (request.GET.get('q') or '').strip()
    items = listar_catalogo(org, q=q)
    flash = request.session.pop('catalogo_flash', None)
    return render(request, 'portal/catalogo.html', {
        'org': org,
        'items': items,
        'filtro_q': q,
        'total': items.count(),
        'flash': flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_crear(request):
    from .nat_catalogo_service import crear_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        try:
            crear_catalogo(org, request.POST, files=request.FILES)
            request.session['catalogo_flash'] = 'Producto agregado al catálogo de recomendaciones.'
            return redirect('/portal/catalogo/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/catalogo_form.html', {
        'org': org,
        'item': None,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_editar(request, item_id: int):
    from core.models import ProductoCatalogo

    from .nat_catalogo_service import actualizar_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(ProductoCatalogo, pk=item_id, cliente=org)
    error = None
    if request.method == 'POST':
        try:
            actualizar_catalogo(item, request.POST, files=request.FILES)
            request.session['catalogo_flash'] = f'«{item.nombre}» actualizado.'
            return redirect('/portal/catalogo/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/catalogo_form.html', {
        'org': org,
        'item': item,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios(request):
    from .nat_catalogo_service import listar_precios

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    q = (request.GET.get('q') or '').strip()
    items = listar_precios(org, q=q)
    flash = request.session.pop('precios_flash', None)
    return render(request, 'portal/precios.html', {
        'org': org,
        'items': items,
        'filtro_q': q,
        'total': items.count(),
        'flash': flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios_crear(request):
    from .nat_catalogo_service import crear_precio

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        try:
            crear_precio(org, request.POST)
            request.session['precios_flash'] = 'SKU agregado a la lista de precios.'
            return redirect('/portal/precios/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/precios_form.html', {
        'org': org,
        'item': None,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios_editar(request, item_id: int):
    from core.models import ProductoComercial

    from .nat_catalogo_service import actualizar_precio

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(ProductoComercial, pk=item_id, cliente=org)
    error = None
    if request.method == 'POST':
        try:
            actualizar_precio(item, request.POST)
            request.session['precios_flash'] = f'«{item.sku}» actualizado.'
            return redirect('/portal/precios/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/precios_form.html', {
        'org': org,
        'item': item,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_plantilla(request):
    from django.http import HttpResponse

    from .nat_catalogo_service import generar_plantilla_excel_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    buf = generar_plantilla_excel_nat()
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = 'attachment; filename="plantilla-nat-productos-precios.xlsx"'
    return resp


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_importar(request):
    from .nat_catalogo_service import importar_excel_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    resultado = None
    if request.method == 'POST':
        archivo = request.FILES.get('archivo')
        if not archivo:
            error = 'Seleccione un archivo Excel (.xlsx).'
        elif not archivo.name.lower().endswith(('.xlsx', '.xlsm')):
            error = 'Solo se aceptan archivos .xlsx'
        else:
            try:
                resultado = importar_excel_nat(org, archivo)
                request.session['catalogo_flash'] = (
                    f"Importación: productos +{resultado['productos_creados']}/"
                    f"~{resultado['productos_actualizados']}, "
                    f"precios +{resultado['precios_creados']}/"
                    f"~{resultado['precios_actualizados']}. "
                    f"Errores: {resultado['productos_errores'] + resultado['precios_errores']}."
                )
                if not resultado['detalle']:
                    return redirect('/portal/catalogo/')
            except ValueError as exc:
                error = str(exc)
            except Exception as exc:
                error = f'No se pudo leer el Excel: {exc}'

    return render(request, 'portal/catalogo_importar.html', {
        'org': org,
        'error': error,
        'resultado': resultado,
    })


@portal_login_required
def portal_margen(request):
    """Uso agregado de la calculadora margen + enlaces para compartir en WA."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from calculadora_margen.analytics import resumen_uso_cliente
    from calculadora_margen.links import urls_margen_cliente

    dias = 30
    try:
        dias = max(7, min(90, int(request.GET.get('dias', 30))))
    except (TypeError, ValueError):
        dias = 30

    links = urls_margen_cliente(org)
    stats = resumen_uso_cliente(org.pk, dias=dias)

    return render(request, 'portal/margen.html', {
        'org': org,
        'links': links,
        'stats': stats,
        'dias': dias,
    })

