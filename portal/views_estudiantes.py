"""Estudiantes y Excel del portal (extracto R6)."""
from __future__ import annotations

import logging

from django.shortcuts import get_object_or_404, redirect, render

logger = logging.getLogger(__name__)

from core.certificados.models_certificados import Certificado
from core.curso.drip_schedule import max_modulo_alcanzado
from core.models import Estudiante, ProgresoEstudiante, SolicitudSoporte

from .capabilities import requiere_modulo
from .exports import (
    filas_reenganche_sin_modulo,
    respuesta_excel_avance_estudiantes,
    respuesta_excel_plantilla,
    validar_filtros_export,
)
from .metricas_ejecutivas import detalle_estudiantes_learning
from .vistas_base import (
    _estudiantes_org,
    _filtrar_pqrs_por_tipo_proyecto,
    _filtros_portal_cursos_grupos,
    _portal_org,
    portal_login_required,
)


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
        logger.exception('portal_estudiante_gamificacion')

    mensajes_recientes = []
    try:
        from core.models import WhatsappLog
        if estudiante.telefono:
            mensajes_recientes = list(
                WhatsappLog.objects.filter(telefono=estudiante.telefono)
                .order_by('-fecha')[:6]
            )
    except Exception:
        logger.exception('portal_estudiante_mensajes')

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
