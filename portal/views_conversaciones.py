"""Conversaciones y línea de tiempo del portal (extracto R6)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from core.models import Estudiante

from .capabilities import requiere_modulo
from .timeline_service import timeline_organizacion
from .utils import enviar_whatsapp_respuesta, limpiar_numero_whatsapp
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('cursos')
def portal_conversaciones(request):
    """Historial WhatsApp de los participantes de la organización."""
    from core.analitica.conversaciones_service import construir_contexto_inbox
    from django.contrib import messages

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_responder = request.portal_usuario.rol == 'admin'

    if request.method == 'POST' and puede_responder:
        estudiante_raw = request.POST.get('estudiante_id', '').strip()
        telefono = request.POST.get('telefono', '').strip()
        texto = request.POST.get('mensaje', '').strip()
        est = None
        if estudiante_raw.isdigit():
            est = Estudiante.objects.filter(pk=int(estudiante_raw), cliente=org, activo=True).first()
        if est:
            telefono = est.telefono
        if texto and telefono:
            if enviar_whatsapp_respuesta(telefono, texto):
                messages.success(request, 'Mensaje enviado por WhatsApp.')
            else:
                messages.error(request, 'No se pudo enviar el mensaje. Verifique ventana 24 h o plantilla.')
        redirect_url = '/portal/conversaciones/'
        if est:
            redirect_url += f'?estudiante={est.pk}'
        elif telefono:
            redirect_url += f'?telefono={limpiar_numero_whatsapp(telefono)}'
        return redirect(redirect_url)

    estudiante_raw = (request.GET.get('estudiante') or '').strip()
    estudiante_id = int(estudiante_raw) if estudiante_raw.isdigit() else None
    page_raw = (request.GET.get('page') or '1').strip()
    page = int(page_raw) if page_raw.isdigit() else 1

    context = construir_contexto_inbox(
        estudiante_id=estudiante_id,
        telefono=(request.GET.get('telefono') or '').strip() or None,
        page=page,
        org_fijo=org,
    )
    context.update({
        'org': org,
        'inbox_base_url': '/portal/conversaciones/',
        'inbox_volver_url': '/portal/dashboard/',
        'inbox_volver_label': 'Dashboard',
        'inbox_modo': 'portal',
        'inbox_allow_reply': puede_responder,
    })
    return render(request, 'portal/conversaciones.html', context)

@portal_login_required
@requiere_modulo('cursos')
def portal_timeline(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/timeline.html', {
        'org': org,
        'eventos': timeline_organizacion(org, limite=50),
    })
