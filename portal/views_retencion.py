"""Vistas portal de retención / Centro de Éxito (/portal/retencion/)."""
from __future__ import annotations

import json

from django.http import JsonResponse
from django.shortcuts import redirect, render

from .agente_retencion import responder_agente_retencion
from .capabilities import requiere_modulo
from .retencion_service import analitica_retencion_portal
from .vistas_base import _filtros_portal_cursos_grupos, _portal_org, portal_login_required


def _curso_filtro_portal(request, org, cursos):
    curso_id = request.GET.get('curso') or None
    curso_id_int = int(curso_id) if curso_id and str(curso_id).isdigit() else None
    if curso_id_int and not cursos.filter(pk=curso_id_int).exists():
        curso_id_int = None
    return curso_id_int


@portal_login_required
@requiere_modulo('cursos')
def portal_retencion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    cursos, grupos = _filtros_portal_cursos_grupos(org)
    curso_id_int = _curso_filtro_portal(request, org, cursos)
    # Primera visita: precargar un curso para que el embudo muestre módulos.
    if curso_id_int is None and 'curso' not in request.GET:
        primero = cursos.first()
        if primero:
            curso_id_int = primero.pk
    grupo_id = request.GET.get('grupo') or None
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None

    desde = request.GET.get('desde') or ''
    hasta = request.GET.get('hasta') or ''

    data = analitica_retencion_portal(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=desde or None,
        hasta=hasta or None,
    )

    return render(request, 'portal/retencion.html', {
        'org': org,
        'data': data,
        'cursos': cursos,
        'grupos': grupos,
        'filtros': {
            'curso_id': curso_id_int,
            'grupo_id': grupo_id_int,
            'desde': desde,
            'hasta': hasta,
        },
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_retencion_agente(request):
    """Agente de retención (Centro de Éxito). No es Nat."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST requerido'}, status=405)

    org = _portal_org(request)
    if not org:
        return JsonResponse({'error': 'no auth'}, status=401)

    try:
        body = json.loads(request.body.decode('utf-8') or '{}')
    except json.JSONDecodeError:
        body = {}
    pregunta = (body.get('pregunta') or request.POST.get('pregunta') or '').strip()

    cursos, grupos = _filtros_portal_cursos_grupos(org)
    curso_id = body.get('curso') or request.GET.get('curso')
    curso_id_int = int(curso_id) if curso_id and str(curso_id).isdigit() else None
    if curso_id_int and not cursos.filter(pk=curso_id_int).exists():
        curso_id_int = None
    grupo_id = body.get('grupo') or request.GET.get('grupo')
    grupo_id_int = int(grupo_id) if grupo_id and str(grupo_id).isdigit() else None
    if grupo_id_int and not grupos.filter(pk=grupo_id_int).exists():
        grupo_id_int = None

    data = analitica_retencion_portal(
        org,
        curso_id=curso_id_int,
        grupo_id=grupo_id_int,
        desde=(body.get('desde') or None),
        hasta=(body.get('hasta') or None),
    )
    out = responder_agente_retencion(pregunta, data)
    return JsonResponse(out)