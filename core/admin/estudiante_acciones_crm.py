"""Acciones de fila del CRM de estudiantes (extracto R6, solo movimiento)."""
from io import StringIO

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from unfold.decorators import action

from core.admin.estudiantes_listado import NotaEquipoForm


class EstudianteAccionesCrmMixin:
    @action(description='Abrir conversación', url_path='crm-chat', icon='forum', permissions=['view'])
    def crm_abrir_chat(self, request, object_id):
        return redirect(reverse('conversaciones') + f'?estudiante={object_id}')

    @action(description='Diagnosticar', url_path='crm-diagnostico', icon='troubleshoot', permissions=['view'])
    def crm_diagnosticar(self, request, object_id):
        from django.core.management import call_command

        est = self.get_object(request, object_id)
        if est is None:
            messages.error(request, 'No se encontró el estudiante.')
            return redirect('admin:core_estudiante_changelist')
        buf = StringIO()
        try:
            call_command('diagnosticar_telefono', est.telefono or '', stdout=buf)
        except Exception as exc:
            buf.write(f'No se pudo diagnosticar: {exc}')
        contexto = {
            **self.admin_site.each_context(request),
            'title': f'Diagnóstico de {est.nombre}',
            'texto': buf.getvalue(),
        }
        return render(request, 'admin/estudiante_crm_diagnostico.html', contexto)

    @action(
        description='Añadir nota',
        url_path='crm-nota',
        icon='edit_note',
        permissions=['change'],
        dialog={
            'title': 'Nota del equipo',
            'description': 'Queda en esta fila. No se envía por WhatsApp.',
            'form_class': NotaEquipoForm,
            'form_submit_text': 'Guardar',
        },
    )
    def crm_anadir_nota(self, request, form, object_id):
        from django.utils.http import url_has_allowed_host_and_scheme

        from core.models import NotaEstudiante

        lista = reverse('admin:core_estudiante_changelist')
        est = self.get_object(request, object_id)
        if est is None:
            messages.error(request, 'No se encontró el estudiante.')
            return redirect(lista)
        NotaEstudiante.objects.create(
            estudiante=est,
            autor=request.user,
            texto=form.cleaned_data['texto'].strip(),
        )
        messages.success(request, 'Nota guardada.')
        referer = request.META.get('HTTP_REFERER') or ''
        destino = lista
        if (
            url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()})
            and lista in referer
            and '/crm-nota/' not in referer
        ):
            destino = referer
        respuesta = redirect(destino)
        respuesta['HX-Redirect'] = destino
        return respuesta
