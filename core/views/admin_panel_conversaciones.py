"""Inbox conversaciones admin."""
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

def conversaciones_view(request):
    """Vista de conversaciones estilo WhatsApp Web (pantalla completa)."""
    from core.analitica.conversaciones_service import construir_contexto_inbox

    cliente_filtro_raw = (request.GET.get("cliente") or "").strip()
    cliente_filtro_id = int(cliente_filtro_raw) if cliente_filtro_raw.isdigit() else None
    estudiante_raw = (request.GET.get("estudiante") or "").strip()
    estudiante_id = int(estudiante_raw) if estudiante_raw.isdigit() else None
    page_raw = (request.GET.get("page") or "1").strip()
    page = int(page_raw) if page_raw.isdigit() else 1

    context = construir_contexto_inbox(
        cliente_filtro_id=cliente_filtro_id,
        estudiante_id=estudiante_id,
        telefono=(request.GET.get("telefono") or "").strip() or None,
        busqueda=(request.GET.get("q") or "").strip() or None,
        page=page,
    )
    context.update({
        "inbox_base_url": "/admin/conversaciones/",
        "inbox_volver_url": "/admin/",
        "inbox_volver_label": "Panel admin",
        "inbox_modo": "admin",
    })
    if estudiante_id:
        from django.urls import reverse

        context["inbox_volver_url"] = reverse(
            "admin:core_estudiante_change",
            args=[estudiante_id],
        )
        context["inbox_volver_label"] = "Ficha estudiante"
    elif cliente_filtro_id:
        from django.urls import reverse

        context["inbox_volver_url"] = reverse(
            "admin:core_cliente_change",
            args=[cliente_filtro_id],
        )
        context["inbox_volver_label"] = "Ficha cliente"
    return render(request, "admin/conversaciones.html", context)
