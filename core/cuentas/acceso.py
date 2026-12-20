"""Una tabla de usuarios. El admin y la app no se prestan la puerta.

Staff y superusuario entran al admin. Una ficha de portal o una cuenta de
Studio/Aprende no entra al admin, aunque le hayan marcado staff. Staff no
entra al portal, al aula docente ni a Studio.
"""
from __future__ import annotations

MENSAJE_CUENTA_ADMIN = (
    'Esta cuenta es del admin de eki. '
    'Entrá en admin.eki.technology — no uses esa contraseña aquí.'
)


def es_cuenta_admin(user) -> bool:
    return bool(
        user
        and getattr(user, 'is_authenticated', True)
        and (getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False))
    )


def cuenta_de_la_app(user) -> bool:
    if not user or not getattr(user, 'pk', None):
        return False
    from django.apps import apps

    portal_usuario = apps.get_model('portal', 'PortalUsuario')
    cuenta_aula = apps.get_model('studio', 'CuentaAula')
    if portal_usuario.objects.filter(user_id=user.pk).exists():
        return True
    return cuenta_aula.objects.filter(user_id=user.pk).exists()


def cerrar_admin_a_cuentas_de_app() -> None:
    from django.contrib import admin

    original = admin.site.has_permission

    def has_permission(request):
        if not original(request):
            return False
        return not cuenta_de_la_app(request.user)

    admin.site.has_permission = has_permission
