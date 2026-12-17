"""Alta, formulario y guardado de inlines del curso (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.forms_course_engine import CursoCourseEngineForm


class CursoFormularioMixin:
    def add_view(self, request, form_url='', extra_context=None):
        return redirect('admin_curso_nuevo')

    def get_form(self, request, obj=None, change=False, **kwargs):
        # Formulario custom con campos extra; no restringir por fieldsets planos.
        kwargs.pop('fields', None)
        kwargs.pop('exclude', None)
        return CursoCourseEngineForm

    def save_formset(self, request, form, formset, change):
        """Al guardar DocumentoRAG inline, encolar indexación (no bloquear request)."""
        from core.admin.commercial import _encolar_o_indexar_rag_doc

        instances = formset.save(commit=False)
        for instance in instances:
            if isinstance(instance, DocumentoRAG):
                if not instance.subido_por_id:
                    instance.subido_por = request.user
                instance.save()
                if instance.estado == 'pendiente' and instance.archivo:
                    _encolar_o_indexar_rag_doc(
                        request, self, 'DocumentoRAG', instance, show_index_message=False,
                    )
            else:
                instance.save()
        formset.save_m2m()
        # Manejar eliminaciones
        for obj in formset.deleted_objects:
            if isinstance(obj, DocumentoRAG):
                from core.agentes.rag_manager import rag_manager
                rag_manager.eliminar_documento(obj.cliente_id, obj.curso_id, obj.nombre)
            obj.delete()