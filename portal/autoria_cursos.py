"""Portal → constructor/autoría con tenancy. No publica desde rol cliente."""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from core.models import Curso, SeccionModulo
from core.cursos.constructor.servicio import (
    crear_mensaje_texto,
    crear_modulo,
    estructura_curso,
    preview_ensamblado,
    publicar_desde_constructor,
)
from portal.authz import es_eki_ops
from portal.tenancy import assert_same_org


class AutoriaPortalInactiva(Exception):
    """Flag EKI_PORTAL_AUTORIA apagado."""


def portal_autoria_activo() -> bool:
    return bool(getattr(settings, 'EKI_PORTAL_AUTORIA', False))


def _exigir_portal_autoria() -> None:
    if not portal_autoria_activo():
        raise AutoriaPortalInactiva()


def puede_autoria_curso(request, curso: Curso) -> bool:
    pu = getattr(request, 'portal_usuario', None)
    if not pu:
        return False
    if es_eki_ops(request):
        return True
    if pu.rol == 'admin' and curso.cliente_id == pu.organizacion_id:
        return True
    return False


def curso_para_autoria(request, curso_id: int) -> Curso:
    _exigir_portal_autoria()
    curso = get_object_or_404(Curso, pk=curso_id, activo=True)
    if not puede_autoria_curso(request, curso):
        raise PermissionDenied('Sin permiso sobre este curso.')
    if not es_eki_ops(request):
        assert_same_org(curso, request.portal_usuario.organizacion)
    return curso


def obtener_estructura(request, curso_id: int) -> dict:
    curso = curso_para_autoria(request, curso_id)
    return estructura_curso(curso)


def crear_modulo_portal(request, curso_id: int, *, titulo: str, descripcion: str = ''):
    curso = curso_para_autoria(request, curso_id)
    if request.portal_usuario.rol != 'admin' and not es_eki_ops(request):
        raise PermissionDenied('Solo admin de organización puede crear módulos.')
    modulo = crear_modulo(curso, titulo=titulo, descripcion=descripcion)
    if modulo is None:
        raise PermissionDenied('Constructor desactivado (EKI_CONSTRUCTOR_CURSOS).')
    return modulo


def crear_mensaje_texto_portal(
    request,
    bloque_id: int,
    *,
    contenido: str,
    titulo: str = '',
    activo: bool = False,
):
    _exigir_portal_autoria()
    bloque = get_object_or_404(SeccionModulo, pk=bloque_id)
    curso = bloque.modulo.curso
    if not puede_autoria_curso(request, curso):
        raise PermissionDenied('Sin permiso sobre este curso.')
    if not es_eki_ops(request):
        assert_same_org(curso, request.portal_usuario.organizacion)
    if request.portal_usuario.rol != 'admin' and not es_eki_ops(request):
        raise PermissionDenied('Solo admin de organización puede crear mensajes.')
    paso = crear_mensaje_texto(bloque, contenido=contenido, titulo=titulo, activo=activo)
    if paso is None:
        raise PermissionDenied('Constructor desactivado (EKI_CONSTRUCTOR_CURSOS).')
    return paso


def preview_curso_portal(request, curso_id: int) -> dict:
    curso = curso_para_autoria(request, curso_id)
    return preview_ensamblado(curso)


def publicar_curso_portal(request, curso_id: int, *, nota: str = ''):
    """Solo eki_ops; delega en publicar_desde_constructor (requiere flags constructor+versiones)."""
    _exigir_portal_autoria()
    if not es_eki_ops(request):
        raise PermissionDenied('Solo eki_ops puede publicar una versión.')
    curso = get_object_or_404(Curso, pk=curso_id, activo=True)
    return publicar_desde_constructor(curso, nota=nota)