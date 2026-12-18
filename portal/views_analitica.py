"""Vistas portal de analítica y métricas (/portal/analitica/, /portal/metricas/)."""
from __future__ import annotations

import json

from django.http import Http404
from django.shortcuts import redirect, render

from core.analitica.metricas_empresa import calcular_metricas_empresa
from core.models import MetaMetricaEmpresa

from .capabilities import modulos_portal, requiere_modulo
from .analitica_segmentos import personas_segmento
from .inscritos_curso import curso_de_la_org, inscritos_curso
from .metricas_curso import metricas_cursos
from .metricas_ejecutivas import detalle_estudiantes_learning, resumen_ejecutivo_portal
from .ranking_portal import ranking_portal
from .retencion_service import analitica_retencion_portal
from .uso_ia_agentes import uso_ia_por_persona
from .uso_plataforma import uso_plataforma
from .vistas_base import _filtros_portal_cursos_grupos, _portal_org, portal_login_required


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
    cursos = grupos = None
    filtros = {'curso_id': None, 'grupo_id': None, 'desde': '', 'hasta': ''}
    if mods.get('cursos'):
        try:
            from .views_retencion import _curso_filtro_portal

            cursos, grupos = _filtros_portal_cursos_grupos(org)
            curso_id_int = _curso_filtro_portal(request, org, cursos)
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
            filtros = {
                'curso_id': curso_id_int,
                'grupo_id': grupo_id_int,
                'desde': desde,
                'hasta': hasta,
            }
            ce_data = analitica_retencion_portal(
                org,
                curso_id=curso_id_int,
                grupo_id=grupo_id_int,
                desde=desde or None,
                hasta=hasta or None,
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
        'ranking': ranking_portal(org, limite=None),
        'ce_data': ce_data,
        'impacto': impacto,
        'uso_ia': uso_ia,
        'seccion': seccion,
        'cursos': cursos,
        'grupos': grupos,
        'filtros': filtros,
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
def portal_analitica_personas(request):
    """Quiénes entran en una caja: iniciaron, no iniciaron, y el resto de tasas."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    from .views_retencion import _curso_filtro_portal

    cursos, grupos = _filtros_portal_cursos_grupos(org)
    curso_id_int = _curso_filtro_portal(request, org, cursos)
    grupo_id = request.GET.get('grupo') or None
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None
    desde = request.GET.get('desde') or ''
    hasta = request.GET.get('hasta') or ''
    lista = personas_segmento(
        org,
        (request.GET.get('segmento') or '').strip(),
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde or None,
        hasta=hasta or None,
        q=request.GET.get('q') or '',
        page=request.GET.get('page') or 1,
    )
    return render(request, 'portal/analitica_personas.html', {
        'org': org,
        'lista': lista,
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