"""Cobertura territorial del portal (extracto R6)."""
from __future__ import annotations

import json

from django.http import FileResponse, JsonResponse
from django.shortcuts import redirect, render

from core.models import Curso

from .capabilities import requiere_modulo
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura(request):
    """Diversidad territorial: departamentos y municipios del curso."""
    from .cobertura_geo import resumen_cobertura_geografica

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    resumen = resumen_cobertura_geografica(org, None)
    chart_labels = json.dumps(
        [d['departamento'] for d in resumen['por_departamento'][:12]],
        ensure_ascii=False,
    )
    chart_values = json.dumps([d['cantidad'] for d in resumen['por_departamento'][:12]])

    return render(request, 'portal/cobertura.html', {
        'org': org,
        'resumen': resumen,
        'cursos': cursos,
        'chart_labels': chart_labels,
        'chart_values': chart_values,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_api(request):
    """JSON para mapa Leaflet (fase 2: lat/lng por catálogo municipios)."""
    from .cobertura_geo import resumen_cobertura_geografica

    org = _portal_org(request)
    if not org:
        return JsonResponse({'error': 'no auth'}, status=401)

    data = resumen_cobertura_geografica(org, None)
    return JsonResponse(data)


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_geojson(request):
    """GeoJSON departamentos Colombia (DANE, estático en el repo)."""
    from .geo_catalogo import ruta_geojson_departamentos

    path = ruta_geojson_departamentos()
    if not path.is_file():
        return JsonResponse({'error': 'geojson no disponible'}, status=404)
    return FileResponse(path.open('rb'), content_type='application/geo+json')


@portal_login_required
@requiere_modulo('cursos')
def portal_cobertura_municipios_geojson(request):
    """GeoJSON municipios simplificado (coroplético portal)."""
    from .geo_catalogo import ruta_geojson_municipios

    path = ruta_geojson_municipios()
    if not path.is_file():
        return JsonResponse({'error': 'geojson municipios no disponible'}, status=404)
    return FileResponse(path.open('rb'), content_type='application/geo+json')
