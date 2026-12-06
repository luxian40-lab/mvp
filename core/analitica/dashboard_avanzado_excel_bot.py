"""Hoja Bot Comercial del export Excel de métricas admin."""
from collections import defaultdict

from core.analitica.dashboard_avanzado_excel_util import _excel_safe


def rellenar_hoja_bot_comercial_metricas(wb, *, whatsapp_q):
    ws_bot = wb.create_sheet("Bot Comercial")
    ws_bot.append(["Fecha", "Teléfono", "Pregunta", "Respuesta (truncado)", "Fuente RAG"])
    incomings = list(
        whatsapp_q.filter(agente_usado='BOT_COMERCIAL', tipo='INCOMING').order_by('-fecha')[:2000]
    )
    sents = list(
        whatsapp_q.filter(agente_usado='BOT_COMERCIAL', tipo='SENT').order_by('-fecha')[:2000]
    )
    # Emparejamiento simple por teléfono + cercanía temporal
    sents_por_tel = defaultdict(list)
    for s in sents:
        sents_por_tel[s.telefono].append(s)
    for inc in incomings:
        resp = next((s for s in sents_por_tel.get(inc.telefono, []) if s.fecha >= inc.fecha), None)
        fuente = 'RAG' if resp and ('información oficial' in (resp.mensaje or '').lower() or 'base técnica' in (resp.mensaje or '').lower()) else ''
        ws_bot.append([
            _excel_safe(inc.fecha),
            inc.telefono,
            (inc.mensaje or '')[:200],
            (resp.mensaje or '')[:240] if resp else '',
            fuente,
        ])