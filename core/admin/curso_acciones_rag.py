"""Acciones de CursoAdmin: RAG e índice de módulos + clase rápida (R6)."""
from core.admin._common import *  # noqa: F401,F403


class CursoAccionesRagMixin:
    """Mixin con indexación RAG, ver módulos y alta rápida de clase."""

    @admin.action(description='🤖 Indexar documentos RAG de cursos seleccionados')
    def indexar_documentos_rag(self, request, queryset):
        """Encola indexación RAG (nunca bloquea el request HTTP)."""
        from core.admin.commercial import _encolar_o_indexar_rag_doc

        queued = 0
        for curso in queryset:
            for doc in curso.documentos_rag.filter(estado__in=['pendiente', 'error']):
                if not doc.archivo:
                    continue
                doc.estado = 'pendiente'
                doc.save(update_fields=['estado'])
                _encolar_o_indexar_rag_doc(
                    request, self, 'DocumentoRAG', doc, show_index_message=False,
                )
                queued += 1
        self.message_user(
            request,
            f'✅ {queued} documentos en cola (segundo plano).'
            if queued else 'Nada pendiente que indexar.',
        )

    @admin.action(description='📝 Indexar contenido de módulos en RAG')
    def indexar_contenido_modulos(self, request, queryset):
        """Indexa el contenido educativo de los módulos en la BD vectorial."""
        from core.agentes.rag_manager import rag_manager
        total = 0
        for curso in queryset:
            n = rag_manager.indexar_modulos_curso(curso.id)
            total += n
        self.message_user(request, f"✅ {total} chunks indexados desde contenido de módulos.")

    @admin.action(description='📋 Ver módulos de cursos seleccionados')
    def ver_todos_modulos(self, request, queryset):
        """Redirige a la vista de módulos filtrando por los cursos seleccionados"""
        from django.shortcuts import redirect
        curso_ids = ','.join(str(c.id) for c in queryset)
        return redirect(f'/admin/core/modulo/?curso__id__in={curso_ids}')

    @admin.action(description='➕ Añadir clase rápida (abre editor Clase)')
    def añadir_clase_rapida(self, request, queryset):
        """Crea módulo + sección + 1 paso vacío y abre pestaña Clase.

        Camino distinto de ``core.cursos.constructor.crear_modulo``
        (pasos, publicado_wa=False, bloque «Bloque 1»). No unificar sin corte propio.
        """
        if queryset.count() != 1:
            self.message_user(
                request,
                'Seleccione un solo curso para añadir la clase.',
                level=messages.ERROR,
            )
            return
        curso = queryset.first()
        last = curso.modulos.order_by('-numero').first()
        numero = (last.numero + 1) if last else 1
        modo_clases = curso.es_modo_clases()
        with transaction.atomic():
            modulo = Modulo.objects.create(
                curso=curso,
                numero=numero,
                titulo=f'Clase {numero}',
                descripcion='',
                contenido='',
                duracion_dias=7,
                modo_entrega=(
                    Modulo.MODO_ENTREGA_LEGACY if modo_clases else Modulo.MODO_ENTREGA_PASOS
                ),
            )
            sec = SeccionModulo.objects.create(
                modulo=modulo,
                orden=1,
                titulo=f'Clase {numero}',
                activa=True,
            )
            PasoModulo.objects.create(
                modulo=modulo,
                seccion=sec,
                orden=1,
                titulo='Bienvenida',
                contenido='',
                activo=False,
                requiere_listo_para_avanzar=not modo_clases,
            )
        self.message_user(
            request,
            f'Clase {numero} creada. Suba el archivo en la pestaña Clase y active.',
            level=messages.SUCCESS,
        )
        return redirect('admin:core_modulo_change', modulo.pk)