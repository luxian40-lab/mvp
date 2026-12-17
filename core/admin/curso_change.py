"""Contexto de la ficha del curso (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class CursoChangeMixin:
    def change_view(self, request, object_id, form_url='', extra_context=None):
        extra_context = extra_context or {}
        obj = self.get_object(request, object_id)
        if obj:
            from django.db.models import Count
            from django.urls import reverse

            from core.models import Campana, Curso, Estudiante, ProgresoEstudiante
            from core.curso.module_builder import module_builder_habilitado_para_curso
            from core.puentes import contexto_identidad_org

            extra_context.update(contexto_identidad_org(getattr(obj, 'cliente', None)))
            extra_context['eki_curso_experiencia'] = obj.get_modo_aula_display()
            inscritos = ProgresoEstudiante.objects.filter(curso=obj).count()
            completados = ProgresoEstudiante.objects.filter(
                curso=obj,
                completado=True,
            ).count()
            from core.curso.modulo_publicacion import resumen_publicacion_curso, total_modulos_publicados_wa

            extra_context['eki_curso_stats'] = {
                'modulos': obj.modulos.count(),
                'modulos_publicados': (
                    total_modulos_publicados_wa(obj)
                    if not obj.es_modo_clases()
                    else obj.modulos.count()
                ),
                'inscritos': inscritos,
                'completados': completados,
                'pct_completados': (
                    int(round(completados / inscritos * 100))
                    if inscritos
                    else 0
                ),
            }
            extra_context['eki_modulos_publicacion'] = resumen_publicacion_curso(obj)
            ultima = (
                Campana.objects.filter(curso_destino=obj)
                .order_by('-fecha_creacion')
                .first()
            )
            extra_context['eki_curso_ultima_campana'] = ultima
            extra_context['eki_curso_modulos_url'] = (
                reverse('admin:core_modulo_changelist')
                + f'?curso__id__exact={obj.pk}'
            )
            from core.cursos.constructor.camino import contexto_camino_autoria

            camino = contexto_camino_autoria(obj, request)
            extra_context['eki_curso_constructor_url'] = camino['constructor_url']
            extra_context['eki_camino_duplicado'] = camino['camino_duplicado']
            extra_context['eki_builder_legado_activo'] = camino['builder_legado_activo']
            first_mod = obj.modulos.order_by('numero').first()
            extra_context['eki_curso_builder_url'] = None
            if first_mod and camino['builder_legado_activo']:
                extra_context['eki_curso_builder_url'] = reverse(
                    'admin_module_builder',
                    args=[first_mod.pk],
                )
            extra_context['eki_curso_ce_studio_url'] = reverse(
                'admin_course_engine_studio',
                args=[obj.pk],
            )
            extra_context['eki_curso_publicar_modulos_url'] = reverse(
                'admin:core_curso_publicar_modulos',
                args=[obj.pk],
            )
            extra_context['eki_curso_wizard_url'] = reverse('admin_curso_nuevo')
        return super().change_view(request, object_id, form_url, extra_context=extra_context)