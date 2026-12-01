"""Lectura de KPIs agregados desde ResumenDiarioCurso (P7 slice 2)."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.conf import settings

from core.analitica.models_resumen_diario import ResumenDiarioCurso


def resumen_diario_lectura_habilitada() -> bool:
    # Mismo flag que beat/escritura: lectura en paneles solo si el resumen está encendido.
    return bool(getattr(settings, 'EKI_RESUMEN_DIARIO_ENABLED', False))


def _kpis_desde_metricas(metricas: dict[str, Any], *, fuente: str, fecha: date) -> dict[str, Any]:
    return {
        'inscritos': metricas['inscritos'],
        'onboarding': metricas['onboarding'],
        'empezaron': metricas['empezaron'],
        'activos_7d': metricas['activos_7d'],
        'activos_30d': metricas['activos_30d'],
        'certificados_dia': metricas['certificados'],
        'fuente': fuente,
        'fecha': fecha,
    }


def _kpis_desde_fila(row: ResumenDiarioCurso) -> dict[str, Any]:
    return {
        'inscritos': row.inscritos,
        'onboarding': row.onboarding,
        'empezaron': row.empezaron,
        'activos_7d': row.activos_7d,
        'activos_30d': row.activos_30d,
        'certificados_dia': row.certificados,
        'fuente': 'resumen',
        'fecha': row.fecha,
    }


def _encolar_backfill_cliente(cliente_id: int, fecha: date) -> None:
    from core.tareas.analitica import resumen_diario_cliente

    resumen_diario_cliente.delay(cliente_id, fecha.isoformat())


def obtener_kpis_curso(
    cliente_id: int,
    curso_id: int,
    fecha: date | None = None,
) -> dict[str, Any] | None:
    """
    KPIs agregados de un curso para una fecha de cierre.

    Sin fila: calcula en vivo (mismo servicio que el beat) y encola backfill sin bloquear.
    Con EKI_RESUMEN_DIARIO_ENABLED=false retorna None (paneles siguen en vivo).
    """
    if not resumen_diario_lectura_habilitada():
        return None

    from core.analitica.resumen_diario_service import (
        calcular_metricas_resumen_diario,
        fecha_resumen_ultimo_dia_cerrado,
    )

    fecha_cierre = fecha or fecha_resumen_ultimo_dia_cerrado()
    row = ResumenDiarioCurso.objects.filter(
        cliente_id=cliente_id,
        curso_id=curso_id,
        fecha=fecha_cierre,
    ).first()
    if row:
        return _kpis_desde_fila(row)

    metricas = calcular_metricas_resumen_diario(cliente_id, curso_id, fecha_cierre)
    _encolar_backfill_cliente(cliente_id, fecha_cierre)
    return _kpis_desde_metricas(metricas, fuente='vivo', fecha=fecha_cierre)


def _acumular_desde_metricas_vivo(totals: dict[str, Any], metricas: dict[str, Any]) -> None:
    totals['inscritos'] += int(metricas.get('inscritos') or 0)
    totals['activos_7d'] += int(metricas.get('activos_7d') or 0)
    totals['certificados_dia'] += int(metricas.get('certificados') or 0)
    totals['mensajes_entrantes'] += int(metricas.get('mensajes_entrantes') or 0)
    totals['mensajes_salientes'] += int(metricas.get('mensajes_salientes') or 0)
    totals['llm_costo_usd'] += metricas.get('llm_costo_usd') or 0


def obtener_kpis_panel_agregado(fecha: date | None = None) -> dict[str, Any] | None:
    """
    KPIs globales del Inicio admin para el último día cerrado (suma por curso activo).

    Sin filas en resumen: vivo + backfill por cliente (mismo patrón que obtener_kpis_curso).
    Con EKI_RESUMEN_DIARIO_ENABLED=false retorna None.
    """
    if not resumen_diario_lectura_habilitada():
        return None

    from django.db.models import Sum

    from core.analitica.resumen_diario_service import (
        calcular_metricas_resumen_diario,
        fecha_resumen_ultimo_dia_cerrado,
    )
    from core.models import Curso

    fecha_cierre = fecha or fecha_resumen_ultimo_dia_cerrado()
    agg = ResumenDiarioCurso.objects.filter(fecha=fecha_cierre).aggregate(
        inscritos=Sum('inscritos'),
        activos_7d=Sum('activos_7d'),
        certificados_dia=Sum('certificados'),
        mensajes_entrantes=Sum('mensajes_entrantes'),
        mensajes_salientes=Sum('mensajes_salientes'),
        llm_costo_usd=Sum('llm_costo_usd'),
    )
    if agg['inscritos'] is not None:
        return {
            'inscritos': int(agg['inscritos'] or 0),
            'activos_7d': int(agg['activos_7d'] or 0),
            'certificados_dia': int(agg['certificados_dia'] or 0),
            'mensajes_entrantes': int(agg['mensajes_entrantes'] or 0),
            'mensajes_salientes': int(agg['mensajes_salientes'] or 0),
            'llm_costo_usd': agg['llm_costo_usd'] or 0,
            'fuente': 'resumen',
            'fecha': fecha_cierre,
        }

    totals = {
        'inscritos': 0,
        'activos_7d': 0,
        'certificados_dia': 0,
        'mensajes_entrantes': 0,
        'mensajes_salientes': 0,
        'llm_costo_usd': 0,
    }
    clientes_backfill: set[int] = set()
    for row in Curso.objects.filter(activo=True).values('id', 'cliente_id'):
        metricas = calcular_metricas_resumen_diario(row['cliente_id'], row['id'], fecha_cierre)
        _acumular_desde_metricas_vivo(totals, metricas)
        clientes_backfill.add(row['cliente_id'])
    for cliente_id in clientes_backfill:
        _encolar_backfill_cliente(cliente_id, fecha_cierre)
    return {
        **totals,
        'fuente': 'vivo',
        'fecha': fecha_cierre,
    }