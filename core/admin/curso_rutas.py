"""Rutas de voz, publicación y constructor del curso (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class CursoRutasMixin:
    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                '<int:curso_id>/preview-voz/',
                self.admin_site.admin_view(self.preview_voz_curso_view),
                name='core_curso_preview_voz',
            ),
            path(
                '<int:curso_id>/publicar-modulos/',
                self.admin_site.admin_view(self.publicar_modulos_curso_view),
                name='core_curso_publicar_modulos',
            ),
            path(
                '<int:curso_id>/constructor/',
                self.admin_site.admin_view(self.constructor_curso_view),
                name='core_curso_constructor',
            ),
        ]
        return custom + urls

    def preview_voz_curso_view(self, request, curso_id):
        from core.admin.course_engine_voice import preview_voz_curso_view
        return preview_voz_curso_view(request, curso_id)

    def course_engine_voz_preview(self, obj):
        from django.urls import reverse

        from core.admin.course_engine_voice import html_boton_preview_voz
        from core.course_engine.voice_config import resolver_voice_id_curso, resolver_voice_label_curso

        if not obj or not obj.pk:
            return mark_safe('<p style="color:#666;margin:0;">Guarde el curso para probar la voz.</p>')
        url = reverse('admin:core_curso_preview_voz', args=[obj.pk])
        vid = resolver_voice_id_curso(obj)
        label = resolver_voice_label_curso(obj) or 'Voz del curso'
        return html_boton_preview_voz(
            preview_url=url, voice_id=vid, label=label,
            curso_or_modulo_id=obj.pk, es_modulo=False,
        )
    course_engine_voz_preview.short_description = 'Prueba QA'

    def constructor_curso_view(self, request, curso_id):
        from core.cursos.constructor.vistas import constructor_curso_view

        return constructor_curso_view(self, request, curso_id)