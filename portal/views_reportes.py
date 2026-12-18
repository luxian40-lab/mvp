"""Reportes Excel del portal (extracto R6)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from .capabilities import modulos_portal
from .gei_service import parse_filtros_gei
from .vistas_base import _filtros_portal_cursos_grupos, _portal_org, portal_login_required


@portal_login_required
def portal_reportes(request):
    """Centro de descargas Excel para la organización."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    mods = modulos_portal(org)
    cursos, grupos = _filtros_portal_cursos_grupos(org) if mods.get('cursos') else ([], [])
    gei_filtros = parse_filtros_gei(request, org) if mods.get('gei') else {}

    return render(request, 'portal/reportes.html', {
        'org': org,
        'mods': mods,
        'cursos': cursos,
        'grupos': grupos,
        'gei_filtros': gei_filtros,
        'filtros': {
            'curso': request.GET.get('curso', ''),
            'grupo': request.GET.get('grupo', ''),
            'desde': request.GET.get('desde', ''),
            'hasta': request.GET.get('hasta', ''),
        },
    })
