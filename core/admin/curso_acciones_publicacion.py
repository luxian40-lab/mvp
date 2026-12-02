"""Acciones de CursoAdmin: publicar módulos/versión y migrar cohorte (R6)."""
from core.admin._common import *  # noqa: F401,F403


class CursoAccionesPublicacionMixin:
    """Mixin con publicación WA, versión congelada y migración de cohorte."""

    @admin.action(description='Publicar módulos listos (checklist OK)')
    def publicar_modulos_seleccionados(self, request, queryset):
        from core.curso.modulo_publicacion import publicar_modulos_bulk

        total = 0
        errores: list[str] = []
        for curso in queryset:
            n, errs = publicar_modulos_bulk(curso, usuario=request.user)
            total += n
            errores.extend(errs[:3])
        if total:
            messages.success(request, f'{total} módulo(s) publicados para WhatsApp.')
        if errores:
            messages.warning(
                request,
                'Algunos no se publicaron: ' + '; '.join(errores[:5]),
            )
        if not total and not errores:
            messages.info(request, 'No había módulos borrador listos para publicar.')

    def publicar_modulos_curso_view(self, request, curso_id):
        from core.curso.modulo_publicacion import publicar_modulos_bulk

        curso = Curso.objects.filter(pk=curso_id).first()
        if not curso:
            messages.error(request, 'Curso no encontrado.')
            return redirect('admin:core_curso_changelist')
        if not request.user.has_perm('core.change_modulo'):
            messages.error(request, 'Sin permiso.')
            return redirect('admin:core_curso_change', curso_id)
        n, errs = publicar_modulos_bulk(curso, usuario=request.user)
        if n:
            messages.success(request, f'{n} módulo(s) publicados en «{curso.nombre}».')
        if errs:
            messages.warning(request, '; '.join(errs[:5]))
        if not n and not errs:
            messages.info(request, 'No hay módulos borrador listos.')
        return redirect('admin:core_curso_change', curso_id)

    @admin.action(description='Publicar versión del curso')
    def publicar_version_accion(self, request, queryset):
        from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
        from django.template.response import TemplateResponse

        from core.cursos.autoria.servicio import publicar, versiones_activas
        from core.models import ProgresoEstudiante

        if not versiones_activas():
            self.message_user(
                request,
                'EKI_CURSO_VERSIONES está apagado. No se publicó ninguna versión.',
                level=messages.WARNING,
            )
            return None
        if queryset.count() != 1:
            self.message_user(request, 'Elija un solo curso.', level=messages.ERROR)
            return None
        curso = queryset.select_related('version_publicada').get()
        n_activos = ProgresoEstudiante.objects.filter(
            curso=curso, completado=False,
        ).count()
        nota = (request.POST.get('nota') or '').strip()[:200]
        if request.POST.get('post') != 'yes':
            return TemplateResponse(
                request,
                'admin/core/curso/publicar_version_confirm.html',
                {
                    **self.admin_site.each_context(request),
                    'title': 'Publicar versión',
                    'curso': curso,
                    'version_actual': curso.version_publicada,
                    'n_activos': n_activos,
                    'queryset': queryset,
                    'action_checkbox_name': ACTION_CHECKBOX_NAME,
                    'cancel_url': reverse('admin:core_curso_changelist'),
                    'opts': self.model._meta,
                },
            )
        version = publicar(curso, nota=nota)
        if version is None:
            self.message_user(
                request,
                'No se pudo publicar (flag apagado o curso inválido).',
                level=messages.ERROR,
            )
            return None
        self.message_user(
            request,
            (
                f'Publicada v{version.numero}. '
                f'La cohorte activa ({n_activos}) no se movió; '
                f'sigue en su versión de inscripción.'
            ),
            level=messages.SUCCESS,
        )
        return None

    @admin.action(description='Migrar cohorte a la versión publicada')
    def migrar_cohorte_accion(self, request, queryset):
        from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
        from django.template.response import TemplateResponse

        from core.cursos.autoria.servicio import migrar_cohorte, versiones_activas
        from core.models import ProgresoEstudiante

        if not versiones_activas():
            self.message_user(
                request,
                'EKI_CURSO_VERSIONES está apagado. No se migró a nadie.',
                level=messages.WARNING,
            )
            return None
        if queryset.count() != 1:
            self.message_user(request, 'Elija un solo curso.', level=messages.ERROR)
            return None
        curso = queryset.select_related('version_publicada').get()
        version = curso.version_publicada
        if version is None:
            self.message_user(
                request,
                'Ese curso no tiene versión publicada. Publique antes de migrar.',
                level=messages.ERROR,
            )
            return None
        n_afectados = (
            ProgresoEstudiante.objects.filter(curso=curso, completado=False)
            .exclude(curso_version=version)
            .count()
        )
        if request.POST.get('post') != 'yes':
            return TemplateResponse(
                request,
                'admin/core/curso/migrar_cohorte_confirm.html',
                {
                    **self.admin_site.each_context(request),
                    'title': 'Migrar cohorte',
                    'curso': curso,
                    'version': version,
                    'n_afectados': n_afectados,
                    'queryset': queryset,
                    'action_checkbox_name': ACTION_CHECKBOX_NAME,
                    'cancel_url': reverse('admin:core_curso_changelist'),
                    'opts': self.model._meta,
                },
            )
        movidos = migrar_cohorte(curso)
        self.message_user(
            request,
            f'Cohorte migrada: {movidos} progreso(s) anclado(s) a v{version.numero}.',
            level=messages.SUCCESS,
        )
        return None
