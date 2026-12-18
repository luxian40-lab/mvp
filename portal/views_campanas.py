"""Vistas de campañas únicas del portal cliente (extracto R6)."""
from __future__ import annotations

from django.shortcuts import get_object_or_404, redirect, render

from core.models import CampanaUnica, RespuestaCampanaUnica
from core.campanas.campana_respuestas import destinatarios_efectivos_qs

from .capabilities import requiere_modulo
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('cursos')
def campanas_lista(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    campanas = []
    for c in CampanaUnica.objects.filter(cliente=org).order_by('-fecha_creacion'):
        campanas.append({
            'obj': c,
            'dest_count': destinatarios_efectivos_qs(c).count(),
        })

    return render(request, 'portal/campanas.html', {
        'org': org,
        'campanas': campanas,
        'portal_es_admin': getattr(request, 'portal_es_admin', False),
    })


@portal_login_required
@requiere_modulo('cursos')
def campana_detalle(request, campana_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    campana = get_object_or_404(CampanaUnica, pk=campana_id, cliente=org)
    respuestas = (
        RespuestaCampanaUnica.objects.filter(campana=campana)
        .select_related('estudiante')
        .order_by('-fecha_respuesta')
    )
    resp_si = [r for r in respuestas if r.respuesta == 'si']
    resp_no = [r for r in respuestas if r.respuesta == 'no']
    dest_count = destinatarios_efectivos_qs(campana).count()
    pct_si = round(100 * len(resp_si) / dest_count, 1) if dest_count else 0

    return render(request, 'portal/campana_detalle.html', {
        'org': org,
        'campana': campana,
        'dest_count': dest_count,
        'resp_si': resp_si,
        'resp_no': resp_no,
        'pct_si': pct_si,
        'puede_gestionar': getattr(request, 'portal_es_admin', False),
    })
