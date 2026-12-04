"""Contrato de métricas de Analítica ops (admin).

Misma definición que el portal donde el nombre coincide (R2 de
docs/REGLAS_ESTABILIDAD_EKI.md). Universo: estudiantes_analitica(org).
"""
from __future__ import annotations

# Clave → {label, universo, formula, north_star?}
METRICAS_OPS: dict[str, dict] = {
    'activos_7d': {
        'label': 'Activos 7 días',
        'universo': 'analitica',
        'formula': 'personas con avance o mensaje INCOMING en los últimos 7 días',
        'north_star': True,
    },
    'inicio_pct': {
        'label': 'Tasa de inicio',
        'universo': 'analitica',
        'formula': 'iniciaron (avance real) / registrados',
        'north_star': False,
    },
    'culminacion_iniciados_pct': {
        'label': 'Culminación sobre iniciadores',
        'universo': 'analitica',
        'formula': 'terminaron / iniciaron',
        'north_star': False,
    },
    'abandono_2s_pct': {
        'label': 'Abandono 2 semanas',
        'universo': 'analitica',
        'formula': 'en curso (avance real) sin actividad 14d / en curso (avance real)',
        'north_star': False,
        'denominador': 'en_curso_avance_real',
    },
    'en_curso_avance_real': {
        'label': 'En curso (avance real)',
        'universo': 'analitica',
        'formula': (
            'personas con inscripción no completada y avance real '
            '(fecha_ultimo_avance o módulo cerrado); portal.uso_plataforma.ids_en_curso_avance_real'
        ),
        'north_star': False,
    },
    'en_curso_inscripcion_modulo': {
        'label': 'En curso (≥1 módulo)',
        'universo': 'inscripciones',
        'formula': 'inscripciones completado=False y modulos_completados>0 (metricas_empresa / hero)',
        'north_star': False,
    },
    'nps': {
        'label': 'NPS',
        'universo': 'notas_cierre_activas',
        'formula': '% promotores (9–10) − % detractores (1–6)',
        'north_star': False,
    },
}


def claves_north_star() -> list[str]:
    return [k for k, m in METRICAS_OPS.items() if m.get('north_star')]


def claves_glance() -> tuple[str, ...]:
    """Orden del strip Carbon en glance de un cliente."""
    return (
        'activos_7d',
        'inicio_pct',
        'culminacion_iniciados_pct',
        'abandono_2s_pct',
        'nps',
    )


def claves_portfolio() -> tuple[str, ...]:
    """Columnas del ranking multi-cliente."""
    return claves_glance()
