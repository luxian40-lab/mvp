"""Formularios del admin de Plantillas Meta."""
from django import forms
from unfold.forms import BaseDialogForm

from core.campanas.models_campana_meta import PlantillaMeta, variables_en
from core.campanas.plantilla_meta_editor import lineas_disponibles
from core.campanas.plantilla_meta_reglas import bloqueo_envio


class PlantillaMetaAdminForm(forms.ModelForm):
    linea = forms.ChoiceField(
        required=False,
        label='Línea',
        help_text='La plantilla se crea en la cuenta Meta de esa línea. No cruza de WABA.',
    )

    class Meta:
        model = PlantillaMeta
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from core.lineas.campana import waba_de_linea

        opciones = lineas_disponibles()
        self.fields['linea'].choices = opciones
        obj = self.instance
        if obj and getattr(obj, 'waba_id', ''):
            for phone, _nombre in opciones:
                if waba_de_linea(phone) == obj.waba_id:
                    self.initial['linea'] = phone
                    break
        elif opciones and 'linea' not in self.initial:
            self.initial['linea'] = opciones[0][0]
        enviado = bool(obj and obj.pk and obj.estado not in ('BORRADOR', 'ERROR', ''))
        self.fields['linea'].required = bool(opciones) and not enviado
        if enviado:
            self.fields['linea'].disabled = True

    def clean_linea(self):
        from core.lineas.campana import waba_de_linea

        phone = (self.cleaned_data.get('linea') or '').strip()
        if not phone:
            return phone
        if not waba_de_linea(phone):
            raise forms.ValidationError(
                'Esa línea no tiene cuenta Meta (WABA) en el entorno. '
                'No se puede crear la plantilla ahí.'
            )
        return phone

    def save(self, commit=True):
        from core.lineas.campana import waba_de_linea

        obj = super().save(commit=False)
        if obj.estado in ('BORRADOR', 'ERROR', '') or not obj.pk:
            phone = (self.cleaned_data.get('linea') or '').strip()
            if phone:
                obj.waba_id = waba_de_linea(phone)
        if commit:
            obj.save()
            self.save_m2m()
        return obj


class EnviarPruebaPlantillaForm(BaseDialogForm):
    linea = forms.ChoiceField(label='Línea', choices=[])
    telefono = forms.CharField(label='Número destino', initial='573026480629', max_length=20)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        opciones = lineas_disponibles()
        self.fields['linea'].choices = opciones or [('', 'Sin línea configurada')]
        plantilla = PlantillaMeta.objects.filter(pk=self.object_id).first()
        self.plantilla = plantilla
        if plantilla is None:
            return
        for numero in sorted(set(variables_en(plantilla.cuerpo))):
            self.fields[f'var_{numero}'] = forms.CharField(
                label=f'Variable {{{{{numero}}}}} del mensaje',
                required=True,
            )
        for numero in sorted(set(variables_en(plantilla.header_texto))):
            self.fields[f'var_h_{numero}'] = forms.CharField(
                label=f'Variable {{{{{numero}}}}} del encabezado',
                required=True,
            )
        botones = variables_en(plantilla.boton_1_url) + variables_en(plantilla.boton_2_url)
        for numero in sorted(set(botones)):
            self.fields[f'var_b_{numero}'] = forms.CharField(
                label=f'Variable {{{{{numero}}}}} del botón',
                required=True,
            )

    def clean(self):
        limpio = super().clean()
        motivo = bloqueo_envio(self.plantilla)
        if motivo:
            self.add_error('telefono', motivo)
        if not limpio.get('linea'):
            self.add_error('linea', 'No hay una línea de Meta configurada.')
        return limpio