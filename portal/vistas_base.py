"""Ayudas compartidas del portal. No importa vistas: si lo hiciera, el ciclo vuelve."""
from __future__ import annotations

from django.db.models import Count
from django.shortcuts import redirect

from core.analitica.models_extras import GrupoEstudiantes
from core.models import Curso, Estudiante, ProgresoEstudiante

from .capabilities import categorias_pqrs_portal, modulos_portal
from .tenancy import scoped_to_org


def _portal_org(request):
    if not getattr(request, 'portal_usuario', None):
        return None
    return request.portal_usuario.organizacion


def _estudiantes_org(org):
    return scoped_to_org(Estudiante.objects.all(), org).annotate(
        cursos_count=Count('progresos__curso', distinct=True),
    ).order_by('nombre')


def portal_login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not getattr(request, 'portal_usuario', None):
            return redirect('/portal/login/')
        return view_func(request, *args, **kwargs)

    return wrapper


def _filtrar_pqrs_por_tipo_proyecto(queryset, org):
    categorias = categorias_pqrs_portal(org)
    if categorias is None:
        return queryset
    return queryset.filter(categoria__in=categorias)


def _agentes_hub(org, mods: dict) -> list[dict]:
    """Tarjetas estilo AI Skills Toolbox — todos los agentes/herramientas del portal."""
    items: list[dict] = []
    if mods.get('nat'):
        items.append({
            'titulo': 'Agente Nat',
            'categoria': 'Comercial',
            'desc': 'Agrónoma IA en WhatsApp: catálogo, precios y conversaciones.',
            'url': '/portal/nat/',
            'tag': 'IA comercial',
            'tono': 'purple',
        })
    if mods.get('cursos'):
        items.extend([
            {
                'titulo': 'Calculadora de margen',
                'categoria': 'Finanzas',
                'desc': 'Costos, margen y simulación de precio para estudiantes.',
                'url': '/portal/margen/',
                'tag': 'Herramienta',
                'tono': 'green',
            },
            {
                'titulo': 'Centro de Éxito',
                'categoria': 'Retención',
                'desc': 'Riesgo, reenganche y agente de retención para coordinadores.',
                'url': '/portal/retencion/',
                'tag': 'IA predictiva',
                'tono': 'blue',
            },
            {
                'titulo': 'Conocimiento curso',
                'categoria': 'RAG',
                'desc': 'Documentos e IA por curso — base para Course Engine y PQRS.',
                'url': '/portal/conocimiento/',
                'tag': 'RAG',
                'tono': 'neutral',
            },
        ])
    if mods.get('gei'):
        items.append({
            'titulo': 'Inventario GEI',
            'categoria': 'Sostenibilidad',
            'desc': 'Fichas, formularios y emisiones de huella.',
            'url': '/portal/gei/',
            'tag': 'GEI',
            'tono': 'green',
        })
    return items


def _modulo_facilitador_ia(org):
    mods = modulos_portal(org)
    return mods.get('cursos') or mods.get('gei')


def _filtros_portal_cursos_grupos(org):
    """Cursos de la org y cursos generales de eki donde ya hay inscritos de esa org."""
    from django.db.models import Q

    inscritos = ProgresoEstudiante.objects.filter(estudiante__cliente=org).values('curso_id')
    cursos = Curso.objects.filter(
        Q(cliente=org, activo=True) | Q(pk__in=inscritos, cliente__isnull=True, activo=True)
    ).distinct().order_by('orden', 'nombre')
    grupos = GrupoEstudiantes.objects.filter(cliente=org, activo=True).order_by('nombre')
    return cursos, grupos
