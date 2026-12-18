"""Gamificación del portal (extracto R6)."""
from __future__ import annotations

from django.db.models import Count
from django.shortcuts import redirect, render

from core.models import Curso

from .capabilities import requiere_modulo
from .ranking_portal import ranking_portal
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('cursos')
def portal_gamificacion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from core.gamificacion import Badge, BadgeEstudiante
    from core.gamificacion.modo import gamificacion_activa, get_modo_gamificacion, modo_usa_calificacion

    from .tenancy import filtros_curso_grupo_org

    curso_raw = request.GET.get('curso')
    curso_id_int, _ = filtros_curso_grupo_org(org, curso_raw, None)
    curso_sel = (
        Curso.objects.filter(pk=curso_id_int, cliente=org).first()
        if curso_id_int
        else None
    )

    ranking_data = ranking_portal(org, curso_id=curso_id_int, limite=30)
    modo = get_modo_gamificacion(org)

    medallas_catalogo = []
    if gamificacion_activa(org):
        badges = list(Badge.objects.filter(activo=True).order_by('nombre')[:24])
        counts = {
            row['badge_id']: row['c']
            for row in BadgeEstudiante.objects.filter(
                estudiante__cliente=org,
                badge_id__in=[b.id for b in badges],
            ).values('badge_id').annotate(c=Count('id'))
        }
        for b in badges:
            medallas_catalogo.append({
                'badge': b,
                'otorgadas': counts.get(b.id, 0),
            })

    return render(request, 'portal/gamificacion.html', {
        'org': org,
        'gamificacion_activa': gamificacion_activa(org),
        'modo_label': ranking_data.get('modo_label', ''),
        'es_calificacion': modo_usa_calificacion(org),
        'ranking': ranking_data.get('ranking', []),
        'columna_valor': ranking_data.get('columna_valor', ''),
        'cursos': Curso.objects.filter(cliente=org, activo=True).order_by('nombre'),
        'filtro_curso': curso_id_int,
        'curso_seleccionado': curso_sel,
        'medallas_catalogo': medallas_catalogo,
        'modo': modo,
    })
