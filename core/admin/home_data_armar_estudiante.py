"""Métricas de estudiantes para el inicio del admin (bloque de _armar)."""
from __future__ import annotations

from django.db.models import Count, Q


def metricas_estudiante_inicio(*, puede_est: bool, inicio_mes) -> tuple[int, int, int, int]:
    """activas, sin_progreso, completaron, avance_pct."""
    if not puede_est:
        return 0, 0, 0, 0
    from core.models import Estudiante, ProgresoEstudiante

    activas = Estudiante.objects.filter(activo=True).count()
    sin_progreso = (
        Estudiante.objects.filter(activo=True)
        .annotate(np=Count('progresos'))
        .filter(np=0)
        .count()
    )
    completaron = (
        ProgresoEstudiante.objects.filter(
            completado=True,
            fecha_completado__gte=inicio_mes,
        )
        .values('estudiante_id')
        .distinct()
        .count()
    )
    avance = _avance_promedio()
    return activas, sin_progreso, completaron, avance


def _avance_promedio() -> int:
    """Porcentaje medio. Denominador = módulos publicados en WhatsApp (o todos, si el curso es de clases)."""
    from core.models import ProgresoEstudiante

    filas = list(
        ProgresoEstudiante.objects.annotate(
            total=Count(
                'curso__modulos',
                filter=Q(curso__modo_aula='clases') | Q(curso__modulos__publicado_wa=True),
                distinct=True,
            ),
            hechos=Count(
                'modulos_completados',
                filter=(
                    Q(curso__modo_aula='clases')
                    | Q(modulos_completados__modulo__publicado_wa=True)
                ),
                distinct=True,
            ),
        )
        .filter(total__gt=0)
        .values_list('hechos', 'total')
    )
    if not filas:
        agg = ProgresoEstudiante.objects.aggregate(
            total=Count('id'),
            done=Count('id', filter=Q(completado=True)),
        )
        total = int(agg['total'] or 0)
        if not total:
            return 0
        return int(round(int(agg['done'] or 0) / total * 100))
    ratios = [hechos / total for hechos, total in filas if total]
    if not ratios:
        return 0
    return int(round(sum(ratios) / len(ratios) * 100))