"""Cursos del portal: lista, alta, flujo y módulo (extracto R6)."""
from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect, render

from core.models import Curso, Modulo

from .capabilities import requiere_modulo
from .tenancy import scoped_to_org
from .vistas_base import _portal_org, portal_login_required


# Catálogo público de eki.com.co/programas, verificado el 30 de octubre de 2026.
PROGRAMAS_FABRICA = (
    {
        'titulo': 'Innovación e IA para nuevos emprendedores',
        'desc': 'Propósito, cliente y una prueba en chiquito, con apoyo de IA.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/emprendimiento-agro-rural',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-innovacion.jpg?v=20261002a',
    },
    {
        'titulo': 'Maquinaria y herramientas',
        'desc': 'Criterio de uso, seguridad y cuándo no conviene comprar.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/maquinaria-herramientas-agro',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-maquinaria.jpg',
    },
    {
        'titulo': 'Gestión de tiempo y productividad personal en el campo',
        'desc': 'Ver en qué se va el día y dejar un ritmo que sí se sostenga.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/comercializacion-ventas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-tiempo.jpg?v=20261002a',
    },
    {
        'titulo': 'Agricultura digital e IA',
        'desc': 'Qué del celular sí sirve en finca y qué es humo.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/agricultura-digital-ia',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-digital.jpg',
    },
    {
        'titulo': 'Introducción a un modelo de negocios rural sostenible',
        'desc': 'Ver el negocio completo: qué ofrece, a quién, qué lo sostiene y qué lo pone en riesgo.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/modelo-negocio-rural-sostenible',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-modelo-sostenible.jpg?v=20261029a',
    },
    {
        'titulo': 'Comercialización y ventas',
        'desc': 'Precio, cliente y canales para vender lo que ya produce con menos dependencia.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/comercializacion-y-ventas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-comercializacion.jpg?v=20261029a',
    },
    {
        'titulo': 'Gestión de costos agropecuarios',
        'desc': 'Saber cuánto cuesta producir y si el cultivo o los animales están dejando.',
        'tag': 'Vitrina',
        'url': 'https://www.eki.com.co/programas/gestion-costos-agropecuarios',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
    },
    {
        'titulo': 'Tome las riendas de su dinero',
        'desc': 'La forma de ver hoy cómo se estudia en eki, con la plata de la semana.',
        'tag': 'Demo',
        'url': 'https://www.eki.com.co/programas/tome-las-riendas',
        'imagen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
    },
)


@portal_login_required
@requiere_modulo('cursos')
def cursos_lista(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    url_margen = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/calculadora-margen/'
    url_mercado = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/mercado-gtm/'
    url_herramientas = (getattr(settings, 'MARGEN_PUBLIC_URL', '') or 'https://margen.eki.technology').rstrip('/') + '/'

    from mvp_project.static_safe import static_safe

    return render(request, 'portal/cursos.html', {
        'org': org,
        'programas': PROGRAMAS_FABRICA,
        'url_margen': url_margen,
        'url_mercado': url_mercado,
        'url_herramientas': url_herramientas,
        'img_tool_margen': 'https://www.eki.com.co/assets/programas/prog-riendas.jpg',
        'img_tool_mercado': 'https://www.eki.com.co/assets/programas/prog-ventas.jpg',
        'fab_wheel_url': static_safe('portal/fabrica/smart_skills_wheel.png'),
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_crear_stub(request):
    """Crea un curso vacío y abre Course Engine."""
    org = _portal_org(request)
    pu = getattr(request, 'portal_usuario', None)
    if not org or not pu or pu.rol not in ('admin', 'eki_ops'):
        messages.error(request, 'Sin permiso para crear cursos.')
        return redirect('/portal/cursos/')

    n = Curso.objects.filter(cliente=org).count() + 1
    curso = Curso.objects.create(
        cliente=org,
        nombre=f'Nuevo curso {n}',
        descripcion='Curso creado desde Fábrica de competencias. Completa con Course Engine.',
        activo=True,
        orden=n,
    )
    Modulo.objects.create(
        curso=curso,
        numero=1,
        titulo='Módulo 1',
        descripcion='Primer módulo — edítalo en Course Engine.',
        contenido='',
    )
    messages.success(request, f'Curso «{curso.nombre}» creado. Ábrelo en Course Engine.')
    return redirect(f'/portal/cursos/{curso.id}/course-engine/')


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_flujo(request, curso_id: int):
    """Estructura del curso: solo módulos (sin quién llegó a cada uno)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    curso = scoped_to_org(Curso.objects.all(), org).filter(pk=curso_id, activo=True).first()
    if not curso:
        raise Http404

    modulos = list(
        Modulo.objects.filter(curso=curso)
        .annotate(pasos_count=Count('pasos', distinct=True))
        .order_by('numero', 'id')
    )
    cursos = Curso.objects.filter(cliente=org, activo=True).order_by('orden', 'nombre')
    puede_editar = getattr(getattr(request, 'portal_usuario', None), 'rol', '') in (
        'admin', 'eki_ops',
    )
    return render(request, 'portal/curso_flujo.html', {
        'org': org,
        'cursos': cursos,
        'curso': curso,
        'modulos': modulos,
        'puede_editar': puede_editar,
    })


@portal_login_required
@requiere_modulo('cursos')
def portal_curso_agregar_modulo(request, curso_id: int):
    """Crea un módulo vacío al final del curso (admin / eki_ops)."""
    if request.method != 'POST':
        return redirect(f'/portal/cursos/{curso_id}/flujo/')

    org = _portal_org(request)
    pu = getattr(request, 'portal_usuario', None)
    if not org or not pu or pu.rol not in ('admin', 'eki_ops'):
        messages.error(request, 'Sin permiso para agregar módulos.')
        return redirect('/portal/cursos/')

    curso = scoped_to_org(Curso.objects.all(), org).filter(pk=curso_id).first()
    if not curso:
        raise Http404

    ultimo = Modulo.objects.filter(curso=curso).order_by('-numero').first()
    siguiente = int(ultimo.numero) + 1 if ultimo else 1
    nuevo = Modulo.objects.create(
        curso=curso,
        numero=siguiente,
        titulo=f'Nuevo módulo {siguiente}',
        descripcion='',
        contenido='',
        modo_entrega=Modulo.MODO_ENTREGA_PASOS,
        publicado_wa=False,
    )
    from core.admin.cursos import sembrar_plantilla_modulo

    sembrar_plantilla_modulo(nuevo)
    messages.success(
        request,
        f'Módulo {siguiente} creado como borrador. eki lo arma y publica en el admin; '
        'no llega a WhatsApp hasta revisión.',
    )
    return redirect(f'/portal/cursos/{curso.id}/flujo/')
