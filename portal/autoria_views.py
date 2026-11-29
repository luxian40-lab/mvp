"""API y página mínima de autoría portal (constructor compartido)."""
from __future__ import annotations

import json
from functools import wraps

from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from portal import autoria_cursos as svc
from portal.authz import es_eki_ops
from portal.views import portal_login_required


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}


def _err(msg: str, status: int = 400):
    return JsonResponse({'ok': False, 'error': msg}, status=status)


def _ok(data=None, status: int = 200):
    payload = {'ok': True}
    if data:
        payload.update(data)
    return JsonResponse(payload, status=status)


def _resolver_excepcion(exc: Exception):
    if isinstance(exc, svc.AutoriaPortalInactiva):
        return _err('Autoría portal desactivada', status=404)
    if isinstance(exc, PermissionDenied):
        return _err(str(exc) or 'Sin permiso', status=403)
    if isinstance(exc, ValueError):
        return _err(str(exc), status=400)
    raise exc


def requiere_autoria_portal(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        wants_json = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or 'application/json' in (request.headers.get('Accept') or '')
            or request.path.startswith('/portal/api/autoria/')
        )
        pu = getattr(request, 'portal_usuario', None)
        if not pu or pu.rol not in ('admin', 'eki_ops'):
            if wants_json or request.path.startswith('/portal/api/autoria/'):
                return JsonResponse({'ok': False, 'error': 'Sin permiso'}, status=401)
            return redirect('/portal/login/')
        if not svc.portal_autoria_activo():
            if wants_json or request.path.startswith('/portal/api/autoria/'):
                return JsonResponse({'ok': False, 'error': 'No disponible'}, status=404)
            raise Http404()
        return view_func(request, *args, **kwargs)

    return wrapper


@portal_login_required
@requiere_autoria_portal
@require_http_methods(['GET', 'POST'])
def portal_curso_autoria(request, curso_id: int):
    try:
        curso = svc.curso_para_autoria(request, curso_id)
    except svc.AutoriaPortalInactiva:
        raise Http404()
    except PermissionDenied:
        return redirect('/portal/dashboard/')

    estructura = svc.estructura_curso(curso)
    mensaje_ok = None
    error = None

    if request.method == 'POST' and request.POST.get('action') == 'mensaje_texto':
        bloque_id = request.POST.get('bloque_id')
        contenido = (request.POST.get('contenido') or '').strip()
        try:
            if not bloque_id:
                raise ValueError('bloque_id requerido')
            svc.crear_mensaje_texto_portal(
                request,
                int(bloque_id),
                contenido=contenido,
                titulo=(request.POST.get('titulo') or '').strip(),
            )
            mensaje_ok = 'Mensaje de texto creado.'
            estructura = svc.estructura_curso(curso)
        except PermissionDenied as exc:
            error = str(exc) or 'Sin permiso'
        except ValueError as exc:
            error = str(exc)
        except svc.AutoriaPortalInactiva:
            raise Http404()

    return render(
        request,
        'portal/curso_autoria.html',
        {
            'curso': curso,
            'estructura': estructura,
            'puede_publicar': es_eki_ops(request),
            'mensaje_ok': mensaje_ok,
            'error': error,
        },
    )


@portal_login_required
@requiere_autoria_portal
@require_GET
def api_autoria_estructura(request, curso_id: int):
    try:
        data = svc.obtener_estructura(request, curso_id)
        return _ok({'estructura': data})
    except Exception as exc:
        return _resolver_excepcion(exc)


@portal_login_required
@requiere_autoria_portal
@require_POST
def api_autoria_crear_modulo(request, curso_id: int):
    body = _json_body(request)
    titulo = (body.get('titulo') or request.POST.get('titulo') or '').strip()
    descripcion = (body.get('descripcion') or request.POST.get('descripcion') or '').strip()
    try:
        modulo = svc.crear_modulo_portal(request, curso_id, titulo=titulo, descripcion=descripcion)
        return _ok({'modulo_id': modulo.pk, 'numero': modulo.numero, 'titulo': modulo.titulo})
    except Exception as exc:
        return _resolver_excepcion(exc)


@portal_login_required
@requiere_autoria_portal
@require_POST
def api_autoria_crear_mensaje(request, bloque_id: int):
    body = _json_body(request)
    contenido = (body.get('contenido') or request.POST.get('contenido') or '').strip()
    titulo = (body.get('titulo') or request.POST.get('titulo') or '').strip()
    if 'activo' in body:
        activo = bool(body.get('activo'))
    else:
        activo = request.POST.get('activo') in ('1', 'true', 'on', 'yes')
    try:
        paso = svc.crear_mensaje_texto_portal(
            request,
            bloque_id,
            contenido=contenido,
            titulo=titulo,
            activo=bool(activo),
        )
        return _ok({'paso_id': paso.pk, 'orden': paso.orden})
    except Exception as exc:
        return _resolver_excepcion(exc)


@portal_login_required
@requiere_autoria_portal
@require_GET
def api_autoria_preview(request, curso_id: int):
    try:
        snap = svc.preview_curso_portal(request, curso_id)
        return _ok({'ensamblado': snap})
    except Exception as exc:
        return _resolver_excepcion(exc)


@portal_login_required
@requiere_autoria_portal
@require_POST
def api_autoria_publicar(request, curso_id: int):
    if not es_eki_ops(request):
        return _err('Solo eki_ops puede publicar una versión.', status=403)
    body = _json_body(request)
    nota = (body.get('nota') or request.POST.get('nota') or '').strip()
    try:
        version = svc.publicar_curso_portal(request, curso_id, nota=nota)
        if version is None:
            return _err(
                'No se publicó (EKI_CONSTRUCTOR_CURSOS o EKI_CURSO_VERSIONES apagados).',
                status=409,
            )
        return _ok({'version_id': version.pk, 'numero': version.numero})
    except Exception as exc:
        return _resolver_excepcion(exc)