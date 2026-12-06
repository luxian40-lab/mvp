"""Hoja WhatsApp Logs del export Excel de métricas admin."""
from core.analitica.dashboard_avanzado_excel_util import _excel_safe


def rellenar_hoja_whatsapp_logs_metricas(wb, *, whatsapp_q, hace_30):
    ws_wa = wb.create_sheet("WhatsApp Logs (ultimos 30 dias)")
    ws_wa.append(["Fecha", "Teléfono", "Tipo", "Estado", "Mensaje (truncado 100 chars)", "Error detalle"])
    for log in whatsapp_q.filter(fecha__gte=hace_30).order_by('-fecha')[:5000]:
        ws_wa.append([_excel_safe(log.fecha), log.telefono, log.tipo, log.estado, (log.mensaje or '')[:100], (log.error_detalle or '')[:200]])