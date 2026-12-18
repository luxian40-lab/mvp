"""Vistas portal de Biblioteca de conocimiento (/portal/biblioteca/)."""
from __future__ import annotations

from django.shortcuts import get_object_or_404, redirect, render

from .authz import requiere_portal_admin
from .capabilities import requiere_modulo
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca(request):
    from core.agentes.biblioteca_nat_service import listar_biblioteca
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    categoria = (request.GET.get('categoria') or '').strip()
    cultivo = (request.GET.get('cultivo') or '').strip()
    q = (request.GET.get('q') or '').strip()
    items = listar_biblioteca(org, categoria=categoria, cultivo=cultivo, q=q)
    bib_flash = request.session.pop('bib_flash', None)

    return render(request, 'portal/biblioteca.html', {
        'org': org,
        'items': items,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'filtro_categoria': categoria,
        'filtro_cultivo': cultivo,
        'filtro_q': q,
        'total': items.count(),
        'bib_flash': bib_flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_crear(request):
    from core.agentes.biblioteca_nat_service import crear_desde_formulario
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    ok = False
    if request.method == 'POST':
        try:
            crear_desde_formulario(
                org,
                request.POST,
                archivo=request.FILES.get('archivo'),
                user=request.portal_usuario.user,
            )
            ok = True
            return redirect('/portal/biblioteca/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/biblioteca_form.html', {
        'org': org,
        'item': None,
        'error': error,
        'ok': ok,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'formatos': BibliotecaConocimiento.FORMATO_CHOICES,
        'niveles': BibliotecaConocimiento.NIVEL_CHOICES,
        'fuentes': BibliotecaConocimiento.FUENTE_CHOICES,
        'estados_pub': BibliotecaConocimiento.ESTADO_PUBLICACION_CHOICES,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_editar(request, item_id: int):
    from core.agentes.biblioteca_nat_service import actualizar_item
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(BibliotecaConocimiento, pk=item_id, cliente=org)
    error = None

    if request.method == 'POST':
        try:
            actualizar_item(item, request.POST, archivo=request.FILES.get('archivo'))
            return redirect('/portal/biblioteca/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/biblioteca_form.html', {
        'org': org,
        'item': item,
        'error': error,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
        'formatos': BibliotecaConocimiento.FORMATO_CHOICES,
        'niveles': BibliotecaConocimiento.NIVEL_CHOICES,
        'fuentes': BibliotecaConocimiento.FUENTE_CHOICES,
        'estados_pub': BibliotecaConocimiento.ESTADO_PUBLICACION_CHOICES,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_reindexar(request, item_id: int):
    from core.agentes.biblioteca_nat_service import reindexar_item
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(BibliotecaConocimiento, pk=item_id, cliente=org)
    if request.method == 'POST':
        reindexar_item(item)
        request.session['bib_flash'] = (
            f'«{item.titulo}» en cola de indexación. Actualice la lista en 1–3 min.'
        )
    return redirect('/portal/biblioteca/')


@portal_login_required
@requiere_modulo('nat')
@requiere_portal_admin
def portal_biblioteca_reindexar_todo(request):
    from core.agentes.biblioteca_nat_service import reindexar_publicados

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    if request.method == 'POST':
        encolados = reindexar_publicados(org)
        request.session['bib_flash'] = (
            f'Reindexación en cola: {encolados} documento(s). '
            'Procesamiento en segundo plano (puede tardar varios minutos).'
        )
    return redirect('/portal/biblioteca/')


@portal_login_required
@requiere_modulo('nat')
def portal_biblioteca_subida_masiva(request):
    from core.agentes.biblioteca_nat_service import crear_masivo_desde_archivos
    from core.models import BibliotecaConocimiento

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        archivos = request.FILES.getlist('archivos')
        if not archivos:
            error = 'Seleccione al menos un archivo PDF.'
        elif len(archivos) > 50:
            error = 'Máximo 50 archivos por carga. Divida en tandas.'
        else:
            ok, err = crear_masivo_desde_archivos(
                org,
                archivos,
                user=request.portal_usuario.user,
                categoria=(request.POST.get('categoria') or 'general').strip(),
                cultivo=(request.POST.get('cultivo') or '').strip(),
            )
            request.session['bib_flash'] = (
                f'Subida masiva: {ok} documento(s) en cola de indexación'
                + (f', {err} rechazados.' if err else '. Indexación en segundo plano (1–5 min).')
            )
            return redirect('/portal/biblioteca/')

    return render(request, 'portal/biblioteca_masiva.html', {
        'org': org,
        'error': error,
        'categorias': BibliotecaConocimiento.CATEGORIA_CHOICES,
    })