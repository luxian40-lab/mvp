"""Vistas portal del módulo Nat (/portal/nat/)."""
from __future__ import annotations

from django.shortcuts import redirect, render

from core.models import SolicitudSoporte

from .authz import requiere_portal_admin
from .capabilities import requiere_modulo
from .nat_service import analitica_nat
from .vistas_base import _filtrar_pqrs_por_tipo_proyecto, _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('nat')
def portal_nat(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    data = analitica_nat(org)
    pqrs = (
        SolicitudSoporte.objects.filter(estudiante__cliente=org)
        .select_related('estudiante')
    )
    pqrs = _filtrar_pqrs_por_tipo_proyecto(pqrs, org).order_by('-fecha_solicitud')[:20]

    return render(request, 'portal/nat.html', {
        'org': org,
        'pqrs_recientes': pqrs,
        **data,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_nat_ops(request):
    from .nat_service import reporte_ops_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    try:
        dias = int(request.GET.get('dias') or 30)
    except (TypeError, ValueError):
        dias = 30
    data = reporte_ops_nat(org, dias=dias)
    return render(request, 'portal/nat_ops.html', {
        'org': org,
        **data,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_nat_ops_export(request):
    from django.http import HttpResponse

    from .nat_service import exportar_ops_nat_excel

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    try:
        dias = int(request.GET.get('dias') or 30)
    except (TypeError, ValueError):
        dias = 30
    buf = exportar_ops_nat_excel(org, dias=dias)
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="nat-ops-{org.pk}-{dias}d.xlsx"'
    return resp


@portal_login_required
@requiere_modulo('nat')
@requiere_portal_admin
def portal_nat_documentos(request):
    return redirect('/portal/biblioteca/')