"""Acciones de CursoAdmin: activar/desactivar y copiar (R6, sin cambio de comportamiento)."""
from core.admin._common import *  # noqa: F401,F403


class CursoAccionesActivoMixin:
    """Mixin con acciones de activo y copia. Vive aparte de cursos.py."""

    def _confirmar_activo_cursos(self, request, queryset, *, activar: bool):
        from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
        from django.template.response import TemplateResponse

        action = 'activar_cursos' if activar else 'desactivar_cursos'
        if request.POST.get('post') != 'yes':
            return TemplateResponse(
                request,
                'admin/core/curso/activar_desactivar_confirm.html',
                {
                    **self.admin_site.each_context(request),
                    'title': 'Activar cursos' if activar else 'Desactivar cursos',
                    'activar': activar,
                    'cursos': list(queryset),
                    'queryset': queryset,
                    'action_name': action,
                    'action_checkbox_name': ACTION_CHECKBOX_NAME,
                    'cancel_url': reverse('admin:core_curso_changelist'),
                    'opts': self.model._meta,
                },
            )
        count = queryset.update(activo=activar)
        if activar:
            self.message_user(request, f'{count} curso(s) activado(s).')
        else:
            self.message_user(request, f'{count} curso(s) desactivado(s).')
        return None

    @admin.action(description='Activar cursos seleccionados')
    def activar_cursos(self, request, queryset):
        return self._confirmar_activo_cursos(request, queryset, activar=True)

    @admin.action(description='Desactivar cursos seleccionados')
    def desactivar_cursos(self, request, queryset):
        return self._confirmar_activo_cursos(request, queryset, activar=False)

    @admin.action(description='📋 Copiar a otro cliente…')
    def copiar_a_otro_cliente(self, request, queryset):
        from django.shortcuts import redirect

        ids = ','.join(str(c.pk) for c in queryset)
        return redirect(f'/admin/copiar-curso/?cursos={ids}')

    @admin.action(description='📋 Copiar a Analytics (Pruebas) — legacy')
    def copiar_a_analytics_pruebas(self, request, queryset):
        from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
        from django.template.response import TemplateResponse

        from core.curso.copiar_cursos import (
            CLIENTE_ORIGEN_NOMBRE,
            ClienteOrigenNoEncontrado,
            DESTINO_DEFAULT,
            copiar_cursos_a_pruebas,
            obtener_cliente_analytics_origen,
        )

        try:
            origen = obtener_cliente_analytics_origen()
        except ClienteOrigenNoEncontrado as e:
            self.message_user(request, str(e), level='error')
            return None
        fuera = queryset.exclude(cliente=origen)
        elegibles = list(queryset.filter(cliente=origen))
        if not elegibles:
            self.message_user(
                request,
                f'No hay cursos de «{CLIENTE_ORIGEN_NOMBRE}» en la selección.',
                level='error',
            )
            return None
        if request.POST.get('post') != 'yes':
            return TemplateResponse(
                request,
                'admin/core/curso/copiar_analytics_confirm.html',
                {
                    **self.admin_site.each_context(request),
                    'title': 'Copiar a Analytics (Pruebas)',
                    'origen_nombre': CLIENTE_ORIGEN_NOMBRE,
                    'destino_nombre': DESTINO_DEFAULT['nombre'],
                    'cursos': elegibles,
                    'n_fuera': fuera.count(),
                    'queryset': queryset,
                    'action_checkbox_name': ACTION_CHECKBOX_NAME,
                    'cancel_url': reverse('admin:core_curso_changelist'),
                    'opts': self.model._meta,
                },
            )
        if fuera.exists():
            self.message_user(
                request,
                f'Solo se copian cursos del cliente «{CLIENTE_ORIGEN_NOMBRE}» '
                f'(id={origen.pk}). {fuera.count()} curso(s) de otro cliente ignorados.',
                level='warning',
            )
        result = copiar_cursos_a_pruebas(
            curso_ids=[c.pk for c in elegibles],
        )
        self.message_user(
            request,
            f'✅ {result.total_copiados} curso(s) copiados a {result.destino.nombre}.',
        )
        return None
