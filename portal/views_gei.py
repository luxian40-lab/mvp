"""Vistas HTML del módulo GEI en el portal (/portal/gei/)."""
from __future__ import annotations

import json

from django.shortcuts import get_object_or_404, redirect, render

from core.models import Curso

from .capabilities import puede_editar_config_gei_portal, requiere_modulo
from .gei_config import (
    formulario_editable_por_org,
    obtener_formulario_org,
    queryset_formularios_org,
)
from .gei_exports import respuesta_excel_fichas_gei
from .gei_factores import filas_factores_portal
from .gei_service import analitica_gei, parse_filtros_gei
from .gei_sandbox import (
    GEI_SANDBOX_CUPOS_DEFAULT,
    aplicar_post_sandbox,
    asegurar_cupos_sandbox,
    queryset_sandbox_org,
    resumen_slot,
)
from .vistas_base import _portal_org, portal_login_required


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