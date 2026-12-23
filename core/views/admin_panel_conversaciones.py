"""Inbox conversaciones admin."""
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

from core.canal.utils_telefono import normalizar_telefono
from core.models import WhatsappLog


def _ultimo_phone_id_por_telefono() -> dict[str, str]:
    """Teléfono normalizado → phone_id del mensaje más reciente con línea."""
    mapping: dict[str, str] = {}
    qs = (
        WhatsappLog.objects.exclude(phone_id='')
        .order_by('-fecha')
        .values_list('telefono', 'phone_id')
    )
    for tel_raw, phone_id in qs.iterator(chunk_size=500):
        key = normalizar_telefono(tel_raw or '')
        if key and key not in mapping:
            mapping[key] = phone_id
    return mapping


def _filtrar_grupos_por_linea(grupos: list, phone_id_filtro: str, tel_phone: dict[str, str]) -> list:
    if not phone_id_filtro:
        return grupos
    out = []
    for grupo in grupos:
        contactos = []
        for c in grupo['contactos']:
            linea_contacto = tel_phone.get(c.get('telefono') or '')
            if not linea_contacto or linea_contacto == phone_id_filtro:
                contactos.append(c)
        if contactos:
            out.append({**grupo, 'contactos': contactos})
    return out


def _contar_contactos(grupos: list) -> int:
    return sum(len(g.get('contactos') or []) for g in grupos)


@staff_member_required
def conversaciones_view(request):
    """Vista de conversaciones estilo WhatsApp Web (pantalla completa)."""
    from core.analitica.conversaciones_service import construir_contexto_inbox

    cliente_filtro_raw = (request.GET.get("cliente") or "").strip()
    cliente_filtro_id = int(cliente_filtro_raw) if cliente_filtro_raw.isdigit() else None
    estudiante_raw = (request.GET.get("estudiante") or "").strip()
    estudiante_id = int(estudiante_raw) if estudiante_raw.isdigit() else None
    page_raw = (request.GET.get("page") or "1").strip()
    page = int(page_raw) if page_raw.isdigit() else 1
    linea_filtro = (request.GET.get("linea") or "").strip()

    context = construir_contexto_inbox(
        cliente_filtro_id=cliente_filtro_id,
        estudiante_id=estudiante_id,
        telefono=(request.GET.get("telefono") or "").strip() or None,
        busqueda=(request.GET.get("q") or "").strip() or None,
        page=page,
    )

    from core.campanas.plantilla_meta_editor import lineas_disponibles

    lineas_opciones = lineas_disponibles()
    linea_ids = {pid for pid, _ in lineas_opciones if pid}
    if linea_filtro and linea_filtro not in linea_ids:
        linea_filtro = ''

    if linea_filtro:
        tel_phone = _ultimo_phone_id_por_telefono()
        grupos = _filtrar_grupos_por_linea(context['grupos_cliente'], linea_filtro, tel_phone)
        context['grupos_cliente'] = grupos
        context['total_contactos'] = _contar_contactos(grupos)

    context.update({
        "linea_filtro": linea_filtro,
        "lineas_opciones": lineas_opciones,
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
