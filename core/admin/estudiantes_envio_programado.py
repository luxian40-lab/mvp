"""Formulario e inline de EnvioProgramado (campañas / grupos)."""
from django import forms

from core.admin._common import *  # noqa: F401,F403


class EnvioProgramadoForm(forms.ModelForm):
    media_file_upload = forms.FileField(
        label='Subir archivo desde PC',
        required=False,
        help_text='Opcional. Guarda el archivo en storage/S3 y completa URL del Archivo.',
    )

    class Meta:
        model = EnvioProgramado
        exclude = (
            'fecha_envio_real',
            'total_destinatarios',
            'total_enviados',
            'total_fallidos',
            'error',
            'fecha_creacion',
            'creado_por',
        )

    def save(self, commit=True):
        instance = super().save(commit=False)
        uploaded_file = self.cleaned_data.get('media_file_upload')
        if uploaded_file:
            instance.media_url = guardar_upload_admin_media(
                uploaded_file,
                carpeta='envios_programados',
                prefix='media',
            )
            instance.incluir_media = True
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class EnvioProgramadoInline(admin.TabularInline):
    """Envíos programados dentro de una campaña"""
    model = EnvioProgramado
    form = EnvioProgramadoForm
    extra = 0
    fields = (
        'nombre', 'tipo', 'fecha_programada', 'estado', 'mensaje',
        'incluir_media', 'media_url', 'media_file_upload', 'fecha_envio_real',
    )
    readonly_fields = ('fecha_envio_real',)
    show_change_link = True