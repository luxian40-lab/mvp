"""Hoja Progreso por Curso del export Excel de métricas admin."""
from core.analitica.dashboard_avanzado_excel_util import _excel_safe
from core.models import PerfilGamificacion


def rellenar_hoja_progreso_metricas(wb, *, progresos_q):
    ws_prog = wb.create_sheet("Progreso por Curso")
    ws_prog.append(
        [
            "Estudiante",
            "Teléfono",
            "Curso",
            "Módulo actual",
            "Completado",
            "Fecha completado",
            "Puntos acumulados",
        ]
    )
    puntos_por_est = {
        p.estudiante_id: p.puntos_totales for p in PerfilGamificacion.objects.filter(estudiante_id__in=progresos_q.values_list('estudiante_id', flat=True))
    }
    for p in progresos_q:
        ws_prog.append([
            p.estudiante.nombre if p.estudiante_id else '',
            (p.estudiante.telefono or '').strip() if p.estudiante_id else '',
            p.curso.nombre if p.curso_id else '',
            p.modulo_actual.numero if p.modulo_actual_id else '',
            "Sí" if p.completado else "No",
            _excel_safe(p.fecha_completado),
            puntos_por_est.get(p.estudiante_id, 0),
        ])