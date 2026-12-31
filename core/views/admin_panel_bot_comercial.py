"""Vista admin Bot Comercial IA."""
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

@staff_member_required
def bot_comercial_admin_view(request):
    """Vista administrativa para operación del Bot Comercial IA."""
    from datetime import timedelta
    from django.urls import reverse
    from django.utils import timezone as dj_tz

    from ..models import DocumentoRAGComercial, WhatsappLog
    from ..rag_comercial_manager import rag_comercial_manager

    endpoint_path = '/webhook/ia-bot-comercial/'
    endpoint_url = request.build_absolute_uri(endpoint_path)
    cliente_id = int(
        getattr(settings, 'BOT_COMERCIAL_CLIENTE_ID', 0) or 0
    )
    canal_rag = str(getattr(settings, 'BOT_COMERCIAL_RAG_CANAL', 'bot_comercial') or 'bot_comercial')

    docs_qs = DocumentoRAGComercial.objects.filter(cliente_id=cliente_id if cliente_id > 0 else None, canal=canal_rag)
    total_docs = docs_qs.count()
    total_docs_indexados = docs_qs.filter(estado='indexado').count()

    chunks_total = 0
    if rag_comercial_manager.disponible:
        chunks_total = rag_comercial_manager.contar_chunks(cliente_id=cliente_id, canal=canal_rag)

    hace_7 = dj_tz.now() - timedelta(days=7)
    bc_in = WhatsappLog.objects.filter(
        tipo='INCOMING', agente_usado='BOT_COMERCIAL', fecha__gte=hace_7
    ).count()
    bc_out = WhatsappLog.objects.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', fecha__gte=hace_7
    ).count()
    bc_read = WhatsappLog.objects.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', estado__iexact='READ'
    ).count()
    bc_delivered = WhatsappLog.objects.filter(
        tipo='SENT', agente_usado='BOT_COMERCIAL', estado__iexact='DELIVERED'
    ).count()
    callback_general = request.build_absolute_uri('/webhook/whatsapp/')

    context = {
        'endpoint_path': endpoint_path,
        'endpoint_url': endpoint_url,
        'bot_comercial_whatsapp_number': getattr(settings, 'BOT_COMERCIAL_WHATSAPP_NUMBER', ''),
        'bot_comercial_cliente_id': getattr(settings, 'BOT_COMERCIAL_CLIENTE_ID', ''),
        'bot_comercial_rag_canal': canal_rag,
        'bot_comercial_force_routing': bool(getattr(settings, 'BOT_COMERCIAL_FORCE_ROUTING', False)),
        'bot_comercial_openai_model': getattr(settings, 'BOT_COMERCIAL_OPENAI_MODEL', ''),
        'bot_comercial_vision_model': getattr(settings, 'BOT_COMERCIAL_VISION_MODEL', ''),
        'rag_comercial_disponible': rag_comercial_manager.disponible,
        'rag_comercial_total_docs': total_docs,
        'rag_comercial_docs_indexados': total_docs_indexados,
        'rag_comercial_chunks_total': chunks_total,
        'bot_comercial_incoming_7d': bc_in,
        'bot_comercial_sent_7d': bc_out,
        'bot_comercial_read_total': bc_read,
        'bot_comercial_delivered_total': bc_delivered,
        'memory_turnos': int(getattr(settings, 'BOT_COMERCIAL_MEMORY_TURNOS', 12) or 12),
        'memory_chars': int(getattr(settings, 'BOT_COMERCIAL_MEMORY_MAX_CHARS', 3600) or 3600),
        'twilio_status_callback_configured': bool(
            str(getattr(settings, 'TWILIO_STATUS_CALLBACK_URL', '') or '').strip()
        ),
        'twilio_status_callback_example': callback_general,
        'whatsapp_log_admin_url': reverse('admin:core_whatsapplog_changelist'),
    }
    return render(request, 'admin/bot_comercial.html', context)
