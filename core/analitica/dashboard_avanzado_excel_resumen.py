"""Hoja Resumen del export Excel de métricas admin."""
from core.analitica.models_extras import GrupoEstudiantes
from core.models import ModuloCompletado


def rellenar_hoja_resumen_metricas(wb, *, grupo_id, estudiantes_q, whatsapp_q, progresos_q):
    ws_resumen = wb.active
    ws_resumen.title = "Resumen"
    ws_resumen.append(["Métrica", "Valor", "Periodo"])
    if grupo_id:
        grupo_nombre = (
            GrupoEstudiantes.objects.filter(id=grupo_id).values_list('nombre', flat=True).first() or f"#{grupo_id}"
        )
        ws_resumen.append(["Grupo filtrado", grupo_nombre, "Actual"])
    ws_resumen.append(["Estudiantes activos", estudiantes_q.filter(activo=True).count(), "Actual"])
    ws_resumen.append(["Mensajes enviados", whatsapp_q.filter(tipo='SENT').count(), "Actual"])
    ws_resumen.append(["Mensajes recibidos", whatsapp_q.filter(tipo='INCOMING').count(), "Actual"])
    ws_resumen.append(["Cursos completados", progresos_q.filter(completado=True).count(), "Actual"])
    ws_resumen.append(["Módulos completados", ModuloCompletado.objects.filter(progreso__in=progresos_q).count(), "Actual"])
    ws_resumen.append(["Tránsito DELIVERED", whatsapp_q.filter(tipo='SENT', estado__iexact='DELIVERED').count(), "Actual"])
    ws_resumen.append(["Tránsito READ", whatsapp_q.filter(tipo='SENT', estado__iexact='READ').count(), "Actual"])
    ws_resumen.append(["Sesiones bot comercial", whatsapp_q.filter(agente_usado='BOT_COMERCIAL').count(), "Actual"])