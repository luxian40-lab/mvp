"""Hubs de soporte y configuración (extracto R6)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from .vistas_base import _portal_org, portal_login_required


@portal_login_required
def portal_soporte_hub(request):
    """Hub Soporte — Feedback + PQRS (FAQ / Conocimiento IA ocultos del menú)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/soporte_hub.html', {
        'org': org,
        'pendientes_count': getattr(request, 'pendientes_count', 0),
    })

@portal_login_required
def portal_configuracion(request):
    """Hub Configuración — perfil, usuarios, suscripción."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    return render(request, 'portal/configuracion.html', {
        'org': org,
        'portal_es_admin': getattr(request, 'portal_es_admin', False)
            or getattr(getattr(request, 'portal_usuario', None), 'rol', '') == 'admin',
    })
