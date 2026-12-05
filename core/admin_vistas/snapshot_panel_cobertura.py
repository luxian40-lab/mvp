"""Cobertura geo y feed de actividad del snapshot Inicio."""
from __future__ import annotations

import logging
from typing import Any, Callable

from django.db.models import Count

from core.models import Estudiante
from core.admin_vistas.views_cobertura_admin import get_cobertura_global

logger = logging.getLogger(__name__)


def _panel_snapshot_cobertura_y_actividad(
    *,
    est_activos: int,
    relativo_fn: Callable,
) -> tuple[dict, list, int, list[dict[str, Any]]]:
    """Mapa/cobertura + últimos eventos (IA o aprendizaje)."""
    mapa = {
        'total_estudiantes': est_activos,
        'departamentos_distintos': 0,
        'municipios_distintos': 0,
        'con_municipio_mapeado': 0,
        'generated_at': '',
    }
    cobertura: list = []
    depts_con_estudiantes = 0
    try:
        geo = get_cobertura_global(force=False)
        mapa = {
            'total_estudiantes': geo.get('total_estudiantes') or est_activos,
            'departamentos_distintos': geo.get('departamentos_distintos') or 0,
            'municipios_distintos': geo.get('municipios_distintos') or 0,
            'con_municipio_mapeado': geo.get('con_municipio_mapeado') or 0,
            'generated_at': geo.get('generated_at') or '',
        }
        top = geo.get('por_departamento') or []
        max_n = top[0]['cantidad'] if top else 1
        cobertura = [
            {
                'nombre': d['departamento'],
                'n': d['cantidad'],
                'pct': int(round(d['cantidad'] / max_n * 100)) if max_n else 0,
            }
            for d in top[:8]
        ]
        depts_con_estudiantes = mapa['departamentos_distintos']
    except Exception:
        logger.exception('panel_snapshot_cobertura_global_fail')
        dept_rows = list(
            Estudiante.objects.filter(activo=True)
            .exclude(departamento__isnull=True)
            .exclude(departamento='')
            .values('departamento')
            .annotate(n=Count('id'))
            .order_by('-n')[:8]
        )
        max_dept = max((d['n'] for d in dept_rows), default=1)
        cobertura = [
            {
                'nombre': d['departamento'],
                'n': d['n'],
                'pct': int(round(d['n'] / max_dept * 100)),
            }
            for d in dept_rows
        ]
        depts_con_estudiantes = len(dept_rows)

    actividad: list[dict[str, Any]] = []
    try:
        from core.models import EventoIA

        for ev in EventoIA.objects.order_by('-created_at')[:6]:
            actividad.append(
                {
                    'texto': (ev.tipo or 'evento').replace('_', ' '),
                    'cuando': ev.created_at,
                    'relativo': relativo_fn(ev.created_at),
                }
            )
    except Exception:
        logger.exception('snapshot_panel_actividad_evento_ia_fail')
    if not actividad:
        try:
            from core.models import EstudianteEventoAprendizaje

            for ev in EstudianteEventoAprendizaje.objects.select_related('estudiante').order_by(
                '-created_at'
            )[:6]:
                nombre = ''
                if ev.estudiante_id:
                    nombre = (ev.estudiante.nombre or '')[:40]
                actividad.append(
                    {
                        'texto': f"{ev.tipo.replace('_', ' ')}"
                        + (f' · {nombre}' if nombre else ''),
                        'cuando': ev.created_at,
                        'relativo': relativo_fn(ev.created_at),
                    }
                )
        except Exception:
            logger.exception('snapshot_panel_actividad_evento_aprendizaje_fail')

    return mapa, cobertura, depts_con_estudiantes, actividad