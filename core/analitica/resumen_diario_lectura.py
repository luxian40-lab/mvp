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