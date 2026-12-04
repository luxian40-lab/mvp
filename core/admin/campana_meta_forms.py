"""Formularios y filtros del admin de Campañas Meta."""
import json

from django import forms
from django.contrib import admin
from unfold.forms import BaseDialogForm

from core.campanas.campana_audiencia import (
    filtrar_estado,
    reglas_efectivas,
    resumir_audiencia,
    texto_confirmacion,
)
from core.campanas.models_campana_meta import CampanaMeta, PlantillaMeta
from core.campanas.plantilla_meta_editor import lineas_disponibles


class ConfirmarEnvioForm(BaseDialogForm):
    confirma = forms.BooleanField(label='Confirmo estos números', required=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.campana = (
            CampanaMeta.objects.filter(pk=self.object_id).select_related('plantilla').first()
            if self.object_id else None
        )
        if self.campana is not None:
            self.fields['confirma'].label = texto_confirmacion(self.campana)

    def clean(self):
        limpio = super().clean()
        campana = self.campana
        if campana is None or not campana.plantilla_id or campana.plantilla.estado != 'APPROVED':
            self.add_error('confirma', 'Meta todavía no aprobó esta plantilla.')
        elif resumir_audiencia(campana)['reciben'] == 0:
            self.add_error('confirma', 'No hay personas que reciban esta campaña.')
        return limpio


class CampanaVistaFilter(admin.SimpleListFilter):
    title = 'Estado'
    parameter_name = 'eki_cm'

    def lookups(self, request, model_admin):
        return (
            ('borradores', 'Borradores'),
            ('programadas', 'Programadas'),
            ('enviadas', 'Enviadas'),
            ('errores', 'Con errores'),
        )

    def queryset(self, request, queryset):
        return filtrar_estado(queryset, self.value() or '')


class CampanaMetaForm(forms.ModelForm):
    personas_ids = forms.CharField(required=False, widget=forms.HiddenInput)
    grupos_ids = forms.CharField(required=False, widget=forms.HiddenInput)
    reglas_json = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = CampanaMeta
        fields = (
            'nombre',
            'es_inicio_flujo',
            'cliente',
            'plantilla',
            'phone_number_id',
            'fecha_programada',
            'dias_repeticion',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instancia = self.instance
        lineas = lineas_disponibles()
        phone = ''
        if self.data:
            phone = (self.data.get('phone_number_id') or '').strip()
        elif instancia.pk:
            phone = (instancia.phone_number_id or '').strip()
        elif lineas:
            phone = lineas[0][0]
        from core.lineas.campana import plantillas_aprobadas_de_linea

        qs = plantillas_aprobadas_de_linea(phone)
        extras = []
        if instancia.pk and instancia.plantilla_id:
            extras.append(instancia.plantilla_id)
        if extras:
            qs = PlantillaMeta.objects.filter(
                pk__in=list(qs.values_list('pk', flat=True)) + extras
            )
        self.fields['plantilla'].queryset = qs.order_by('nombre_interno')
        self.fields['plantilla'].label_from_instance = lambda obj: obj.nombre_interno
        self.fields['plantilla'].label = 'Plantilla'
        self.fields['phone_number_id'] = forms.ChoiceField(
            label='Línea',
            required=False,
            choices=lineas or [('', 'Sin línea configurada')],
            help_text=(
                'Versión Meta = carrusel y agentes. '
                'Modo Twilio (línea 2) = curso lineal, Formador y Compañero, sin menú. '
                'La plantilla debe estar aprobada en la WABA de esa línea.'
            ),
        )
        if instancia.pk and instancia.phone_number_id:
            self.fields['phone_number_id'].initial = instancia.phone_number_id
        elif lineas:
            self.fields['phone_number_id'].initial = lineas[0][0]
        self.fields['fecha_programada'].label = 'Fecha y hora'
        self.fields['fecha_programada'].help_text = 'Vacío envía ahora. La hora es la de Bogotá.'
        self.fields['dias_repeticion'].label = 'Avisar si ya la recibieron en los últimos (días)'
        self.fields['dias_repeticion'].help_text = (
            'El conteo marca a quién se le envió esta plantilla en ese plazo. El envío los incluye igual.'
        )
        self.fields['nombre'].label = 'Nombre de la campaña'
        self.fields['es_inicio_flujo'].label = 'Inicio de flujo'
        self.fields['es_inicio_flujo'].help_text = (
            'Al enviarla, el botón Listo abre habeas, cédula y el curso. '
            'En la línea principal puede abrir el menú Meta; en la línea 2 sigue el curso lineal. '
            'Desmárquela solo si es un recordatorio y no debe reiniciar.'
        )
        if not instancia.pk and not self.data:
            self.initial['es_inicio_flujo'] = True
            self.fields['es_inicio_flujo'].initial = True
        self.fields['cliente'].label = 'Cliente'
        self.fields['cliente'].required = False
        self.fields['cliente'].help_text = 'Opcional. Solo acota los grupos y las personas que se ofrecen.'
        if instancia.pk:
            self.fields['personas_ids'].initial = ','.join(
                str(pk) for pk in instancia.destinatarios.values_list('pk', flat=True)
            )
            grupos = list(instancia.grupos.values_list('pk', flat=True))
            if instancia.grupo_id and instancia.grupo_id not in grupos:
                grupos.append(instancia.grupo_id)
            self.fields['grupos_ids'].initial = ','.join(str(pk) for pk in grupos)
            self.fields['reglas_json'].initial = json.dumps(reglas_efectivas(instancia), ensure_ascii=False)
        else:
            self.fields['reglas_json'].initial = '{}'

    def clean(self):
        from core.lineas.campana import plantilla_sirve_en_linea

        limpio = super().clean()
        motivo = plantilla_sirve_en_linea(
            limpio.get('plantilla'),
            (limpio.get('phone_number_id') or '').strip(),
        )
        if motivo:
            self.add_error('plantilla', motivo)
        return limpio