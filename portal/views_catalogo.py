"""Catálogo, precios y margen del portal (extracto R6)."""
from __future__ import annotations

from django.shortcuts import get_object_or_404, redirect, render

from .capabilities import requiere_modulo
from .vistas_base import _portal_org, portal_login_required


# ── Catálogo de recomendaciones + lista de precios (Nat) ───────────────────


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo(request):
    from .nat_catalogo_service import listar_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    q = (request.GET.get('q') or '').strip()
    items = listar_catalogo(org, q=q)
    flash = request.session.pop('catalogo_flash', None)
    return render(request, 'portal/catalogo.html', {
        'org': org,
        'items': items,
        'filtro_q': q,
        'total': items.count(),
        'flash': flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_crear(request):
    from .nat_catalogo_service import crear_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        try:
            crear_catalogo(org, request.POST, files=request.FILES)
            request.session['catalogo_flash'] = 'Producto agregado al catálogo de recomendaciones.'
            return redirect('/portal/catalogo/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/catalogo_form.html', {
        'org': org,
        'item': None,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_editar(request, item_id: int):
    from core.models import ProductoCatalogo

    from .nat_catalogo_service import actualizar_catalogo

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(ProductoCatalogo, pk=item_id, cliente=org)
    error = None
    if request.method == 'POST':
        try:
            actualizar_catalogo(item, request.POST, files=request.FILES)
            request.session['catalogo_flash'] = f'«{item.nombre}» actualizado.'
            return redirect('/portal/catalogo/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/catalogo_form.html', {
        'org': org,
        'item': item,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios(request):
    from .nat_catalogo_service import listar_precios

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    q = (request.GET.get('q') or '').strip()
    items = listar_precios(org, q=q)
    flash = request.session.pop('precios_flash', None)
    return render(request, 'portal/precios.html', {
        'org': org,
        'items': items,
        'filtro_q': q,
        'total': items.count(),
        'flash': flash,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios_crear(request):
    from .nat_catalogo_service import crear_precio

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    if request.method == 'POST':
        try:
            crear_precio(org, request.POST)
            request.session['precios_flash'] = 'SKU agregado a la lista de precios.'
            return redirect('/portal/precios/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/precios_form.html', {
        'org': org,
        'item': None,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_precios_editar(request, item_id: int):
    from core.models import ProductoComercial

    from .nat_catalogo_service import actualizar_precio

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    item = get_object_or_404(ProductoComercial, pk=item_id, cliente=org)
    error = None
    if request.method == 'POST':
        try:
            actualizar_precio(item, request.POST)
            request.session['precios_flash'] = f'«{item.sku}» actualizado.'
            return redirect('/portal/precios/')
        except ValueError as exc:
            error = str(exc)

    return render(request, 'portal/precios_form.html', {
        'org': org,
        'item': item,
        'error': error,
    })


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_plantilla(request):
    from django.http import HttpResponse

    from .nat_catalogo_service import generar_plantilla_excel_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    buf = generar_plantilla_excel_nat()
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = 'attachment; filename="plantilla-nat-productos-precios.xlsx"'
    return resp


@portal_login_required
@requiere_modulo('nat')
def portal_catalogo_importar(request):
    from .nat_catalogo_service import importar_excel_nat

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    error = None
    resultado = None
    if request.method == 'POST':
        archivo = request.FILES.get('archivo')
        if not archivo:
            error = 'Seleccione un archivo Excel (.xlsx).'
        elif not archivo.name.lower().endswith(('.xlsx', '.xlsm')):
            error = 'Solo se aceptan archivos .xlsx'
        else:
            try:
                resultado = importar_excel_nat(org, archivo)
                request.session['catalogo_flash'] = (
                    f"Importación: productos +{resultado['productos_creados']}/"
                    f"~{resultado['productos_actualizados']}, "
                    f"precios +{resultado['precios_creados']}/"
                    f"~{resultado['precios_actualizados']}. "
                    f"Errores: {resultado['productos_errores'] + resultado['precios_errores']}."
                )
                if not resultado['detalle']:
                    return redirect('/portal/catalogo/')
            except ValueError as exc:
                error = str(exc)
            except Exception as exc:
                error = f'No se pudo leer el Excel: {exc}'

    return render(request, 'portal/catalogo_importar.html', {
        'org': org,
        'error': error,
        'resultado': resultado,
    })


@portal_login_required
def portal_margen(request):
    """Uso agregado de la calculadora margen + enlaces para compartir en WA."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from calculadora_margen.analytics import resumen_uso_cliente
    from calculadora_margen.links import urls_margen_cliente

    dias = 30
    try:
        dias = max(7, min(90, int(request.GET.get('dias', 30))))
    except (TypeError, ValueError):
        dias = 30

    links = urls_margen_cliente(org)
    stats = resumen_uso_cliente(org.pk, dias=dias)

    return render(request, 'portal/margen.html', {
        'org': org,
        'links': links,
        'stats': stats,
        'dias': dias,
    })
