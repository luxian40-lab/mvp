"""Inlines y forms de módulo (R6, extraído de cursos.py)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.cursos import _botones_mover_bloque, asegurar_seccion_y_primer_paso
from core.admin.forms_course_engine import autofill_voice_label, configure_course_engine_voice_field
from unfold.widgets import UnfoldAdminFileFieldWidget
class PreguntaModuloInline(admin.StackedInline):
    """Preguntas de validación del módulo (Mini examen)"""
    model = PreguntaModulo
    extra = 0
    tab = True
    can_delete = True
    show_change_link = True
    verbose_name = 'Pregunta'
    verbose_name_plural = 'Examen'

    fieldsets = (
        ('Pregunta', {
            'fields': ('pregunta',),
            'description': 'Opcional. Solo si el módulo tiene mini examen al final.',
        }),
        ('Opciones de respuesta', {
            'fields': ('opcion_a', 'opcion_b', 'opcion_c', 'opcion_d', 'respuesta_correcta')
        }),
        ('Estado', {
            'fields': ('activa',)
        }),
    )


class SeccionModuloForm(forms.ModelForm):
    """
    Orden oculto por Unfold: filas nuevas llegan sin orden → «campo obligatorio»
    invisible + UniqueConstraint → no guarda el bloque. Igual patrón que Pasos.
    """

    class Meta:
        model = SeccionModulo
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'orden' in self.fields:
            self.fields['orden'].required = False
            self.fields['orden'].widget = forms.HiddenInput()
        if 'titulo' in self.fields:
            self.fields['titulo'].help_text = 'Nombre interno del bloque (no se envía por WhatsApp).'

    def _get_validation_exclusions(self):
        exclude = super()._get_validation_exclusions()
        exclude.add('orden')
        return exclude

    def clean_orden(self):
        try:
            idx = int(str(self.prefix or '0').rsplit('-', 1)[-1])
        except (TypeError, ValueError):
            idx = 0
        raw = None
        if self.data is not None:
            raw = self.data.get(self.add_prefix('orden'))
        if self.instance and self.instance.pk:
            if raw not in (None, '') and str(raw).strip().lstrip('-').isdigit():
                return int(str(raw).strip())
            if self.instance.orden:
                return self.instance.orden
            return idx + 1
        return 900000 + idx

    def validate_unique(self):
        exclude = self._get_validation_exclusions()
        try:
            self.instance.validate_unique(exclude=exclude)
        except ValidationError as e:
            self._update_errors(e)

    def has_changed(self):
        """Fila «Agregar Bloque» vacía no debe invalidar el guardado."""
        if getattr(self, 'empty_permitted', False) and not (self.instance and self.instance.pk):
            if self.data and (self.data.get(self.add_prefix('titulo')) or '').strip():
                return True
            if self.data and self.data.get(self.add_prefix('DELETE')):
                return True
            return False
        return super().has_changed()

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('orden'):
            cleaned['orden'] = self.clean_orden() if 'orden' in self.fields else 1
        return cleaned


class SeccionModuloInlineFormSet(BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if 'orden' in form.fields:
            form.fields['orden'].required = False
            form.fields['orden'].widget = forms.HiddenInput()
            if index is not None and not form.initial.get('orden') and not getattr(form.instance, 'orden', None):
                form.fields['orden'].initial = 900000 + index

    def validate_unique(self):
        return

    def clean(self):
        super().clean()
        seen = set()
        for i, form in enumerate(self.forms):
            if not hasattr(form, 'cleaned_data') or form.cleaned_data is None:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            o = form.cleaned_data.get('orden')
            if o is None or o in seen:
                o = 900000 + i
                form.cleaned_data['orden'] = o
            seen.add(o)


class SeccionModuloInline(admin.TabularInline):
    """Estructura: bloques que agrupan microcontenidos (título no se envía por WhatsApp)."""
    model = SeccionModulo
    form = SeccionModuloForm
    formset = SeccionModuloInlineFormSet
    extra = 0
    tab = True
    can_delete = True
    ordering = ('orden', 'id')
    ordering_field = 'orden'
    hide_ordering_field = True
    show_change_link = True
    verbose_name = 'Bloque'
    verbose_name_plural = 'Estructura'
    fields = ('mover_orden', 'orden', 'activa', 'titulo', 'resumen_pasos')
    readonly_fields = ('mover_orden', 'resumen_pasos')

    @admin.display(description='Orden')
    def mover_orden(self, obj):
        return _botones_mover_bloque(obj, 'seccion')

    @admin.display(description='Materiales')
    def resumen_pasos(self, obj):
        if not obj or not obj.pk:
            return format_html(
                '<span style="color:#94a3b8;font-size:12px;">Guarde para ver</span>'
            )
        n = obj.pasos.filter(activo=True).count()
        return format_html(
            '<span style="font-weight:600;color:#0f766e;">{}</span>'
            '<span style="color:#64748b;font-size:11px;"> activo(s)</span>',
            n,
        )


class PasoModuloForm(forms.ModelForm):
    media_file_upload = forms.FileField(
        label='Subir desde el PC',
        required=False,
        help_text=(
            'Elija PDF, imagen, audio o video. Al Guardar se sube a S3. '
            'Si el guardado falla, vuelva a elegir el archivo.'
        ),
        widget=UnfoldAdminFileFieldWidget(attrs={
            'class': 'eki-paso-file-input',
            'accept': 'video/*,image/*,application/pdf,audio/*',
        }),
    )

    class Meta:
        model = PasoModulo
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'orden' in self.fields:
            # Unfold hide_ordering_field + collapse dejan orden vacío en pasos NUEVOS
            # → "Este campo es obligatorio" y el archivo NUNCA se guarda en S3.
            self.fields['orden'].required = False
            self.fields['orden'].widget = forms.HiddenInput()
            if not self.is_bound and not (self.initial.get('orden') or getattr(self.instance, 'orden', None)):
                try:
                    idx = int(str(self.prefix or '0').rsplit('-', 1)[-1])
                    self.fields['orden'].initial = idx + 1
                except (TypeError, ValueError):
                    self.fields['orden'].initial = 1
        if 'seccion' in self.fields:
            self.fields['seccion'].help_text = (
                'Obligatorio en cada paso. Si la lista está vacía: Estructura → crear bloque → Guardar.'
            )
            self.fields['seccion'].error_messages = {
                **getattr(self.fields['seccion'], 'error_messages', {}),
                'required': 'Elija una sección (bloque). Cree una en Estructura si aún no hay.',
            }
        if 'contenido' in self.fields:
            self.fields['contenido'].help_text = (
                'Texto que ve el estudiante (opcional si solo sube archivo).'
            )
        if 'video_entrega' in self.fields:
            # Sin esto, una fila nueva o un guardado viejo exige el campo y no guarda el paso.
            self.fields['video_entrega'].required = False
            if not (self.initial.get('video_entrega') or getattr(self.instance, 'video_entrega', None)):
                self.fields['video_entrega'].initial = PasoModulo.VIDEO_WHATSAPP
        if 'media_url' in self.fields:
            self.fields['media_url'].label = 'URL en S3 (se completa al Guardar)'
            self.fields['media_url'].required = False
            self.fields['media_url'].help_text = (
                'Tras Guardar con «Subir desde el PC» debe aparecer https://eki-produccion… '
                'No escriba el nombre del archivo aquí.'
            )
            self.fields['media_url'].error_messages = {
                **getattr(self.fields['media_url'], 'error_messages', {}),
                'invalid': (
                    'URL inválida. Deje vacío y use «Subir desde el PC», '
                    'o pegue https://… completo.'
                ),
            }
        inst = self.instance
        if inst and inst.pk and getattr(inst, 'tipo', None) == PasoModulo.TIPO_EVAL_OPC:
            data = inst.opciones_json
            if isinstance(data, dict):
                for letter in ('A', 'B', 'C', 'D'):
                    fname = f'eval_opcion_{letter.lower()}'
                    cur = (getattr(inst, fname, None) or '').strip()
                    if cur:
                        continue
                    val = data.get(letter)
                    if val:
                        self.initial[fname] = str(val)

    def _get_validation_exclusions(self):
        """
        Excluir orden: UniqueConstraint (modulo, orden) corre en full_clean →
        validate_constraints (Django 5.2) ANTES de save_formset renumerar.
        Sin esto: «dato duplicado para orden» al agregar micros o al drag.
        """
        exclude = super()._get_validation_exclusions()
        exclude.add('orden')
        return exclude

    def clean_video_entrega(self):
        value = (self.cleaned_data.get('video_entrega') or '').strip()
        return value or PasoModulo.VIDEO_WHATSAPP

    def clean_orden(self):
        """
        Orden: Unfold/drag a menudo manda vacíos o duplicados en filas nuevas.
        - Existente: respeta POST (drag) o el valor en BD.
        - Nuevo: orden temporal único; ModuloAdmin.save_formset renumerar_orden_1_based.
        """
        try:
            idx = int(str(self.prefix or '0').rsplit('-', 1)[-1])
        except (TypeError, ValueError):
            idx = 0

        raw = None
        if self.data is not None:
            raw = self.data.get(self.add_prefix('orden'))

        if self.instance and self.instance.pk:
            if raw not in (None, '') and str(raw).strip().lstrip('-').isdigit():
                return int(str(raw).strip())
            if self.instance.orden:
                return self.instance.orden
            return idx + 1

        # Alta: no usar 1..n (choca UniqueConstraint con pasos ya guardados).
        return 900000 + idx

    def validate_unique(self):
        """orden ya va en exclusions; renumerar_orden_1_based al guardar."""
        exclude = self._get_validation_exclusions()
        try:
            self.instance.validate_unique(exclude=exclude)
        except ValidationError as e:
            self._update_errors(e)

    def has_changed(self):
        """Filas extra vacías no deben fallar solo por tipo=contenido por defecto."""
        if getattr(self, 'empty_permitted', False) and not (self.instance and self.instance.pk):
            if self._empty_extra_row_has_user_input():
                return True
            return False
        return super().has_changed()

    def _empty_extra_row_has_user_input(self) -> bool:
        if self.files:
            upload_name = self.add_prefix('media_file_upload')
            if self.files.get(upload_name):
                return True
        data = self.data
        if not data:
            return False
        if data.get(self.add_prefix('DELETE')):
            return True
        for name in ('seccion', 'titulo', 'contenido', 'media_url'):
            raw = data.get(self.add_prefix(name))
            if raw is None:
                continue
            if str(raw).strip():
                return True
        return False

    def clean_media_url(self):
        url = (self.cleaned_data.get('media_url') or '').strip()
        if not url:
            return ''
        if '://' not in url:
            raise ValidationError(
                'No use el nombre del archivo aquí. Deje vacío y use «Subir desde el PC», '
                'o pegue una URL https:// completa.'
            )
        return url

    def clean(self):
        cleaned = super().clean()
        self._pending_media_url = None
        self._pending_media_wa_apto = None
        self._pending_media_async = None
        self._reset_media_wa = False
        if not cleaned.get('orden'):
            cleaned['orden'] = self.clean_orden() if 'orden' in self.fields else 1
        uploaded_file = cleaned.get('media_file_upload')
        if uploaded_file and self.instance.pk:
            from core.curso.media_encode_async import limpiar_estado_encode_paso

            limpiar_estado_encode_paso(self.instance.pk)
        if not uploaded_file:
            url_form = (cleaned.get('media_url') or '').strip()
            prev_url = (getattr(self.instance, 'media_url', None) or '').strip()
            if not url_form and prev_url:
                self._reset_media_wa = True
            elif url_form and url_form != prev_url and not uploaded_file:
                self._reset_media_wa = True
            return cleaned
        # Si aún hay errores de otros campos, no subir a S3 (evita huérfanos).
        if self.errors:
            return cleaned
        modulo_id = getattr(self.instance, 'modulo_id', None) or 'sin_modulo'
        try:
            from core.admin._common import guardar_upload_admin_media_resultado

            resultado = guardar_upload_admin_media_resultado(
                uploaded_file,
                carpeta='modulos/pasos',
                prefix=f'modulo_{modulo_id}',
            )
            url = resultado.get('url')
            self._pending_media_wa_apto = resultado.get('media_wa_apto')
            if resultado.get('async_encode'):
                self._pending_media_async = resultado
        except ValidationError as exc:
            msgs = getattr(exc, 'messages', None) or [str(exc)]
            self.add_error('media_file_upload', msgs[0] if len(msgs) == 1 else msgs)
            return cleaned
        if not (url or '').strip():
            self.add_error(
                'media_file_upload',
                'El archivo se subió pero no se obtuvo URL pública. '
                'Reintente o pegue la URL en «URL en S3».',
            )
            return cleaned
        self._pending_media_url = url
        return cleaned

    def save(self, commit=True):
        prev_activo = False
        if self.instance.pk:
            prev_activo = bool(
                PasoModulo.objects.filter(pk=self.instance.pk)
                .values_list('activo', flat=True)
                .first()
            )
        instance = super().save(commit=False)
        pending = getattr(self, '_pending_media_url', None)
        quito_media = bool(getattr(self, '_reset_media_wa', False))
        if pending:
            instance.media_url = pending
            apto = getattr(self, '_pending_media_wa_apto', None)
            if apto is not None:
                instance.media_wa_apto = bool(apto)
            elif pending:
                instance.media_wa_apto = None
            from core.curso.media_pasos_listos import activar_paso_por_subida_staff

            activar_paso_por_subida_staff(instance)
        elif quito_media:
            instance.media_wa_apto = None
        elif prev_activo:
            # Guardar sin tildar «activo» no apaga un video que ya estaba en ruta.
            instance.activo = True
        if not instance.orden:
            instance.orden = 1
        if commit:
            instance.save()
            self.save_m2m()
            if getattr(self, '_reset_media_wa', False) and instance.pk:
                from core.curso.media_encode_async import limpiar_estado_encode_paso

                limpiar_estado_encode_paso(instance.pk)
            async_res = getattr(self, '_pending_media_async', None)
            if async_res and instance.pk:
                from core.curso.media_encode_async import aplicar_resultado_upload_async

                aplicar_resultado_upload_async(
                    async_res,
                    instance.pk,
                    carpeta=async_res.get('carpeta') or 'modulos/pasos',
                    prefix=async_res.get('prefix') or f'modulo_{instance.modulo_id}',
                )
        return instance


class ModuloAdminForm(forms.ModelForm):
    """Form módulo + pestaña Clase simple (escribe el 1er PasoModulo)."""

    clase_texto = forms.CharField(
        label='Texto de la clase',
        required=False,
        widget=forms.Textarea(attrs={'rows': 4, 'style': 'min-width:280px;width:100%;'}),
        help_text='Lo que ve el estudiante (opcional si solo sube archivo/video).',
    )
    clase_archivo = forms.FileField(
        label='Subir material desde el PC',
        required=False,
        help_text=(
            'PDF, imagen, audio o video. Al Guardar se sube a S3. '
            'Si el guardado falla, vuelva a elegir el archivo.'
        ),
        widget=UnfoldAdminFileFieldWidget(attrs={
            'class': 'eki-paso-file-input eki-clase-file-input',
            'accept': 'video/*,image/*,application/pdf,audio/*',
        }),
    )
    clase_url = forms.CharField(
        label='O pegar URL https (opcional)',
        required=False,
        help_text='Solo si ya tiene un enlace público. No escriba video.mp4 a secas.',
        widget=forms.URLInput(attrs={'placeholder': 'https://…', 'style': 'width:100%;max-width:40rem;'}),
    )
    clase_activo = forms.BooleanField(
        label='Clase visible / activa',
        required=False,
        help_text='Márquelo cuando el material esté listo para estudiantes.',
    )
    clase_media_actual = forms.CharField(
        label='Material guardado',
        required=False,
        disabled=True,
        help_text='Se completa solo tras Guardar con archivo o URL.',
    )
    modo_creacion = forms.ChoiceField(
        label='¿Qué vas a hacer?',
        required=False,
        initial='clase',
        choices=(
            ('clase', 'Subir una clase rápido'),
            ('builder', 'Armar por partes (WhatsApp)'),
        ),
        widget=forms.RadioSelect,
        help_text='Rápido = ficha Unfold. Por partes = Module Builder. Se puede cambiar después.',
    )

    class Meta:
        model = Modulo
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from core.curso.module_steps import cuenta_microcontenidos_modulo

        # Form valida contenido con Clase/Estructura; no repetir en Modulo.clean.
        self.instance._eki_skip_contenido_model_clean = True

        self.fields['contenido'].required = False
        if 'descripcion' in self.fields:
            self.fields['descripcion'].required = False
            self.fields['descripcion'].help_text = (
                'Opcional en el alta: si lo deja vacío se usa el título.'
            )
        if 'modo_entrega' in self.fields:
            self.fields['modo_entrega'].required = False
            self.fields['modo_entrega'].help_text = (
                'Recomendado: «Por pasos con listo». Legacy envía todo el módulo de una vez '
                'e ignora microcontenidos. Automático hereda según haya pasos o no.'
            )
        # Unfold no lo pintaba en fieldsets; el POST del navegador llega sin él
        # y tumba Guardar al editar tipo/guía del reto.
        if 'video_resolucion' in self.fields:
            self.fields['video_resolucion'].required = False
        n_micro = cuenta_microcontenidos_modulo(self.instance)
        if not self.instance.pk:
            for fname, field in self.fields.items():
                if fname not in ('curso', 'numero', 'titulo'):
                    field.required = False
            self.fields['contenido'].help_text = (
                'Opcional. Prefiera la pestaña Clase (texto + archivo). '
                'Este campo es solo para modo Legacy.'
            )
            if 'publicado_wa' in self.fields:
                self.fields['publicado_wa'].initial = False
                self.fields['publicado_wa'].help_text = (
                    'Dejelo desmarcado (pausado en WhatsApp) hasta que el checklist esté verde; '
                    'luego active «Activo en WhatsApp» o use «Publicar módulo». '
                    'Pausar no borra el módulo: el estudiante se detiene en el último activo.'
                )
        elif n_micro > 0:
            self.fields['contenido'].help_text = (
                f'Opcional: este módulo ya tiene {n_micro} microcontenido(s). '
                'Use pestaña Clase o Avanzado · Microcontenidos.'
            )
            if n_micro > 1:
                aviso_estructura = (
                    f'Este módulo tiene {n_micro} mensajes. La edición rápida está bloqueada '
                    'para no modificar solo el primero; use Configuración avanzada → Materiales.'
                )
                for nombre in (
                    'clase_texto',
                    'clase_archivo',
                    'clase_url',
                    'clase_activo',
                ):
                    self.fields[nombre].disabled = True
                    self.fields[nombre].help_text = aviso_estructura
        else:
            self.fields['contenido'].help_text = (
                'Obligatorio solo si aún no hay microcontenidos. Use la pestaña Clase.'
            )

        paso = None
        if self.instance and self.instance.pk:
            paso = self.instance.pasos.order_by('orden', 'id').first()
        if paso:
            self.fields['clase_texto'].initial = paso.contenido or ''
            self.fields['clase_activo'].initial = bool(paso.activo)
            self.fields['clase_url'].initial = ''
            media = (paso.media_url or '').strip()
            self.fields['clase_media_actual'].initial = media or '(sin archivo aún)'
        else:
            self.fields['clase_activo'].initial = False
            self.fields['clase_media_actual'].initial = '(sin archivo aún)'

        curso = None
        if self.instance and getattr(self.instance, 'curso_id', None):
            curso = getattr(self.instance, 'curso', None)
        prefer_simple = True
        if curso is not None:
            prefer_simple = curso.es_modo_clases() or (
                self.instance.pk and self.instance.pasos.count() <= 1
            )
        elif not (self.instance and self.instance.pk):
            prefer_simple = True
        self.prefer_clase_simple = prefer_simple
        configure_course_engine_voice_field(self, heredar=True)

        if 'habilitado_desde' in self.fields:
            from core.curso.module_builder_config import formato_habilitado_desde_input

            self.fields['habilitado_desde'].widget = forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'vDateField'},
                format='%Y-%m-%dT%H:%M',
            )
            self.fields['habilitado_desde'].input_formats = [
                '%Y-%m-%dT%H:%M',
                '%Y-%m-%dT%H:%M:%S',
                '%Y-%m-%d %H:%M:%S',
            ]
            if self.instance and self.instance.pk and self.instance.habilitado_desde:
                self.initial.setdefault(
                    'habilitado_desde',
                    formato_habilitado_desde_input(self.instance.habilitado_desde),
                )

    def clean_habilitado_desde(self):
        from core.curso.module_builder_config import parsear_habilitado_desde

        val = self.cleaned_data.get('habilitado_desde')
        if val is None or val == '':
            return None
        if hasattr(val, 'hour'):
            return val
        parsed = parsear_habilitado_desde(str(val))
        if parsed is None:
            raise ValidationError(
                'Fecha drip inválida. Use el selector de fecha y hora (formato AAAA-MM-DD HH:MM).'
            )
        return parsed

    def clean_clase_url(self):
        url = (self.cleaned_data.get('clase_url') or '').strip()
        if not url:
            return ''
        if '://' not in url:
            raise ValidationError(
                'URL inválida. Deje vacío y use «Subir material», o pegue https://… completo.'
            )
        return url

    def clean(self):
        cleaned = super().clean()
        autofill_voice_label(cleaned)
        if not (cleaned.get('descripcion') or '').strip():
            cleaned['descripcion'] = (cleaned.get('titulo') or 'Módulo').strip() or 'Módulo'
        if not cleaned.get('modo_entrega'):
            cleaned['modo_entrega'] = Modulo.MODO_ENTREGA_PASOS
        if not cleaned.get('facilitador_checkpoint'):
            cleaned['facilitador_checkpoint'] = Modulo.FACILITADOR_CP_AUTO
        if cleaned.get('duracion_dias') in (None, ''):
            cleaned['duracion_dias'] = 7
        if cleaned.get('puntaje_minimo_aprobacion') in (None, ''):
            cleaned['puntaje_minimo_aprobacion'] = 70
        if cleaned.get('secciones_por_listo') in (None, ''):
            cleaned['secciones_por_listo'] = 1
        if not cleaned.get('video_resolucion'):
            cleaned['video_resolucion'] = '360p'
        self._clase_pending_media_url = None
        self._clase_pending_media_async = None
        self._clase_reset_media_wa = False
        uploaded = cleaned.get('clase_archivo')
        if not uploaded:
            url_form = (cleaned.get('clase_url') or '').strip()
            prev_url = ''
            if self.instance.pk:
                _, paso_clase = asegurar_seccion_y_primer_paso(self.instance)
                prev_url = (paso_clase.media_url or '').strip()
            if not url_form and prev_url:
                self._clase_reset_media_wa = True
            return cleaned
        # No subir a S3 si ya hay errores de otros campos (evita huérfanos).
        if self.errors:
            return cleaned
        modulo_id = getattr(self.instance, 'pk', None) or 'nuevo'
        try:
            from core.admin._common import guardar_upload_admin_media_resultado

            resultado = guardar_upload_admin_media_resultado(
                uploaded,
                carpeta='modulos/pasos',
                prefix=f'modulo_{modulo_id}',
            )
            url = resultado.get('url')
            if resultado.get('async_encode'):
                self._clase_pending_media_async = resultado
                self._clase_pending_media_wa_apto = None
            else:
                self._clase_pending_media_wa_apto = resultado.get('media_wa_apto')
        except ValidationError as exc:
            msgs = getattr(exc, 'messages', None) or [str(exc)]
            self.add_error('clase_archivo', msgs[0] if len(msgs) == 1 else msgs)
            return cleaned
        if not (url or '').strip():
            self.add_error(
                'clase_archivo',
                'No se obtuvo URL pública. Reintente o pegue https:// en «O pegar URL».',
            )
            return cleaned
        self._clase_pending_media_url = url
        return cleaned

    def clean_contenido(self):
        from core.curso.module_steps import validar_contenido_modulo

        contenido = self.cleaned_data.get('contenido', '')
        if not self.instance.pk:
            return contenido
        tiene_clase = bool(
            (self.cleaned_data.get('clase_texto') or '').strip()
            or self.cleaned_data.get('clase_archivo')
            or (self.cleaned_data.get('clase_url') or '').strip()
            or getattr(self, '_clase_pending_media_url', None)
        )
        validar_contenido_modulo(
            contenido,
            self.instance,
            tiene_clase_simple=tiene_clase,
            data=self.data,
        )
        return contenido


class PasoModuloInlineFormSet(BaseInlineFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        if 'orden' in form.fields:
            form.fields['orden'].required = False
            form.fields['orden'].widget = forms.HiddenInput()
            if index is not None and not form.initial.get('orden') and not getattr(form.instance, 'orden', None):
                # Temporal; clean_orden / save_formset normalizan.
                form.fields['orden'].initial = 900000 + index

    def validate_unique(self):
        """Evita «dato duplicado para orden» entre filas; save_formset renumerar_orden_1_based."""
        return

    def clean(self):
        super().clean()
        from core.curso.module_steps import validar_contenido_modulo

        # Asegura ordenes distintos en cleaned_data (por si Unfold mandó duplicados).
        seen = set()
        for i, form in enumerate(self.forms):
            if not hasattr(form, 'cleaned_data') or form.cleaned_data is None:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            o = form.cleaned_data.get('orden')
            if o is None or o in seen:
                o = 900000 + i
                form.cleaned_data['orden'] = o
            seen.add(o)

        # Errores por fila: sección vacía ya marca el campo; reforzamos mensaje de grupo.
        for form in self.forms:
            if not hasattr(form, 'cleaned_data') or form.cleaned_data is None:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            if form.errors.get('seccion'):
                continue
            if not form.cleaned_data.get('seccion') and (
                form.cleaned_data.get('titulo')
                or form.cleaned_data.get('contenido')
                or form.cleaned_data.get('media_file_upload')
                or form.cleaned_data.get('media_url')
            ):
                form.add_error(
                    'seccion',
                    'Elija una sección. Si no hay opciones: pestaña Estructura → crear bloque → Guardar.',
                )

        # Estructuras heredadas intercaladas siguen funcionando en el motor. No bloquear
        # cambios ajenos al inline (reto, drip, etc.); sí impedir que una edición de pasos
        # conserve o introduzca intercalado.
        pasos_editados = any(
            form.has_changed()
            for form in self.forms
            if hasattr(form, 'cleaned_data') and form.cleaned_data is not None
        )
        if pasos_editados:
            from types import SimpleNamespace

            from core.curso.module_structure import (
                detectar_secciones_intercaladas,
                mensaje_error_intercalado,
            )

            simulados = []
            for form in self.forms:
                if not hasattr(form, 'cleaned_data') or form.cleaned_data is None:
                    continue
                if form.cleaned_data.get('DELETE'):
                    continue
                sec = form.cleaned_data.get('seccion')
                if not sec:
                    continue
                simulados.append(
                    SimpleNamespace(
                        seccion_id=getattr(sec, 'pk', sec),
                        orden=form.cleaned_data.get('orden') or 0,
                        pk=getattr(form.instance, 'pk', None),
                    )
                )
            simulados.sort(key=lambda x: (x.orden, x.pk or 0))
            hall = detectar_secciones_intercaladas(simulados)
            if hall:
                raise ValidationError(mensaje_error_intercalado(hall))

        summaries = []
        contenido = (self.data.get('contenido') or '').strip()
        tiene_clase = bool(
            (self.data.get('clase_texto') or '').strip()
            or (self.data.get('clase_url') or '').strip()
            or (self.files and self.files.get('clase_archivo'))
        )
        try:
            validar_contenido_modulo(
                contenido,
                self.instance,
                pasos_formset=self,
                tiene_clase_simple=tiene_clase,
                data=self.data,
            )
        except ValidationError as exc:
            summaries.extend(list(exc.messages))

        if summaries:
            raise ValidationError(summaries)


class PasoModuloInline(admin.StackedInline):
    """Microcontenidos WhatsApp dentro del módulo (orden + listo)."""
    model = PasoModulo
    form = PasoModuloForm
    formset = PasoModuloInlineFormSet
    extra = 0
    tab = True
    can_delete = True
    ordering = ('orden', 'id')
    ordering_field = 'orden'
    hide_ordering_field = True
    show_change_link = True
    verbose_name = 'Material'
    verbose_name_plural = 'Materiales'
    fieldsets = (
        ('Material', {
            'fields': (
                'mover_orden', 'orden', 'seccion', 'titulo', 'contenido',
                'media_file_upload', 'media_url', 'media_wa_semaforo', 'media_wa_apto', 'activo',
            ),
            'description': (
                '1) Elija bloque  2) Suba archivo  3) Active  4) Guarde. '
                'Video rojo: borre la URL, Guarde, y suba un MP4 nuevo (H.264+AAC). '
                'El encode corre en segundo plano; refresque para ver el semáforo verde.'
            ),
        }),
        ('WhatsApp (*listo* / tipo)', {
            'fields': ('tipo', 'requiere_listo_para_avanzar'),
            'classes': ('collapse',),
        }),
        ('Evaluación A–D', {
            'fields': (
                'eval_opcion_a', 'eval_opcion_b', 'eval_opcion_c', 'eval_opcion_d',
                'respuesta_correcta',
            ),
            'classes': ('collapse',),
        }),
        ('Retroalimentación', {
            'fields': ('feedback_correcto', 'feedback_incorrecto'),
            'classes': ('collapse',),
        }),
        ('JSON legado', {
            'fields': ('opciones_json',),
            'classes': ('collapse',),
        }),
    )
    readonly_fields = ('mover_orden', 'media_wa_semaforo', 'media_wa_apto')
    formfield_overrides = {
        models.TextField: {
            'widget': forms.Textarea(attrs={'rows': 3, 'cols': 50, 'style': 'min-width:280px;'}),
        },
    }

    @admin.display(description='Mover')
    def mover_orden(self, obj):
        return _botones_mover_bloque(obj, 'paso')

    @admin.display(description='Media WA')
    def media_wa_semaforo(self, obj):
        from core.curso.modulo_publicacion import detalle_problema_media_paso, estado_media_paso

        if not obj or not obj.pk:
            return '—'
        _code, label = estado_media_paso(obj)
        prob = detalle_problema_media_paso(obj)
        colors = {
            'ok': ('#e8f5e9', '#2e7d32'),
            'warn': ('#fff8e1', '#f57f17'),
            'fail': ('#ffebee', '#c62828'),
            'na': ('#f5f5f5', '#757575'),
        }
        bg, fg = colors.get(_code, colors['na'])
        detalle_html = ''
        if prob and prob.get('detalle'):
            detalle_html = format_html(
                '<br><span style="font-size:10px;font-weight:500;color:{};max-width:18rem;'
                'display:inline-block;line-height:1.3;">#{} «{}» — {}</span>',
                fg,
                prob.get('orden', ''),
                prob.get('titulo', '')[:40],
                prob.get('detalle', '')[:120],
            )
        return format_html(
            '<span style="background:{};color:{};padding:2px 8px;border-radius:8px;'
            'font-size:11px;font-weight:600;">{}</span>{}',
            bg,
            fg,
            label,
            detalle_html,
        )

    def get_formset(self, request, obj=None, **kwargs):
        self._modulo_inline_parent = obj
        return super().get_formset(request, obj, **kwargs)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'seccion':
            mod = getattr(self, '_modulo_inline_parent', None)
            if mod is not None and mod.pk:
                kwargs['queryset'] = SeccionModulo.objects.filter(modulo_id=mod.pk).order_by(
                    'orden', 'id'
                )
            # Módulo nuevo sin PK: no filtramos; el admin no muestra este inline (ver ModuloAdmin).
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class ArchivoModuloInline(admin.StackedInline):
    """Multimedia a nivel módulo (Legacy / complemento). Preferir media en cada microcontenido."""
    model = ArchivoModulo
    extra = 0
    tab = True
    can_delete = True
    ordering = ('orden', 'id')
    ordering_field = 'orden'
    hide_ordering_field = True
    show_change_link = True
    verbose_name = 'Archivo'
    verbose_name_plural = 'Media (legacy)'

    fieldsets = (
        (None, {
            'fields': ('mover_orden', 'tipo', 'titulo', 'descripcion'),
            'description': 'Opcional. Preferir subir en Clase o en Materiales.',
        }),
        ('Archivo o URL', {
            'fields': ('archivo', 'preview_multimedia', 'url_externa'),
        }),
        ('Configuración', {
            'fields': ('disponible_offline', 'orden', 'activo'),
            'classes': ('collapse',),
        }),
    )
    readonly_fields = ('preview_multimedia', 'mover_orden')

    @admin.display(description='Mover')
    def mover_orden(self, obj):
        return _botones_mover_bloque(obj, 'archivo')

    def preview_multimedia(self, obj):
        """Vista previa del archivo multimedia"""
        if not obj.archivo:
            if obj.url_externa:
                if obj.tipo == 'enlace_externo':
                    return format_html(
                        '<div style="background:#f5f3ff;padding:14px;border-radius:6px;border-left:4px solid #7A4E8E;">'
                        '<strong>🔗 Enlace externo</strong><br>'
                        '<a href="{}" target="_blank" rel="noopener" style="background:#7A4E8E;color:white;'
                        'padding:10px 18px;text-decoration:none;border-radius:6px;display:inline-block;'
                        'font-weight:bold;margin-top:8px;">Abrir en otra pestaña ↗</a>'
                        '<p style="margin-top:10px;color:#5b4d66;font-size:12px;word-break:break-all;">{}</p>'
                        '</div>',
                        obj.url_externa, obj.url_externa,
                    )
                return format_html(
                    '<div style="background:#e0f2fe;padding:12px;border-radius:6px;border-left:4px solid #0284c7;">'
                    '<strong>🔗 URL Externa:</strong><br>'
                    '<a href="{}" target="_blank" style="color:#0284c7;word-break:break-all;">{}</a>'
                    '</div>',
                    obj.url_externa, obj.url_externa
                )
            return format_html('<span style="color:#999;font-style:italic;">⚠️ Sin archivo subido</span>')

        url = obj.archivo.url

        if obj.tipo == 'imagen':
            return format_html(
                '<div style="text-align:center;background:#f9fafb;padding:16px;border-radius:8px;border:2px solid #e5e7eb;">'
                '<img src="{}" style="max-width:100%;max-height:400px;border-radius:6px;box-shadow:0 4px 6px rgba(0,0,0,0.1);" />'
                '<p style="margin-top:12px;color:#6b7280;font-size:12px;">📸 Imagen cargada correctamente</p>'
                '</div>',
                url
            )
        if obj.tipo == 'video':
            return format_html(
                '<div style="background:#f9fafb;padding:16px;border-radius:8px;border:2px solid #e5e7eb;">'
                '<video controls style="max-width:100%;border-radius:6px;box-shadow:0 4px 6px rgba(0,0,0,0.1);">'
                '<source src="{}" type="video/mp4">'
                'Tu navegador no soporta video HTML5.'
                '</video>'
                '<p style="margin-top:12px;color:#6b7280;font-size:12px;">🎥 Video cargado - URL: '
                '<code style="background:#e5e7eb;padding:2px 6px;border-radius:4px;font-size:11px;">{}</code></p>'
                '</div>',
                url, url
            )
        if obj.tipo == 'pdf':
            return format_html(
                '<div style="background:#fef2f2;padding:14px;border-radius:6px;border-left:4px solid #dc2626;">'
                '<a href="{}" target="_blank" style="background:#dc2626;color:white;padding:10px 20px;'
                'text-decoration:none;border-radius:6px;display:inline-block;font-weight:bold;">'
                '📄 Abrir PDF en Nueva Pestaña'
                '</a>'
                '<p style="margin-top:10px;color:#991b1b;font-size:12px;">Archivo: {}</p>'
                '</div>',
                url, obj.archivo.name
            )
        if obj.tipo == 'audio':
            return format_html(
                '<div style="background:#f9fafb;padding:16px;border-radius:8px;border:2px solid #e5e7eb;">'
                '<audio controls style="width:100%;">'
                '<source src="{}" type="audio/mpeg">'
                'Tu navegador no soporta audio HTML5.'
                '</audio>'
                '<p style="margin-top:12px;color:#6b7280;font-size:12px;">🎵 Audio cargado</p>'
                '</div>',
                url
            )
        return format_html(
            '<div style="background:#f0fdf4;padding:14px;border-radius:6px;border-left:4px solid #16a34a;">'
            '<a href="{}" target="_blank" style="color:#16a34a;font-weight:bold;">📎 Ver Archivo</a>'
            '<p style="margin-top:8px;color:#166534;font-size:12px;">{}</p>'
            '</div>',
            url, obj.archivo.name
        )
    preview_multimedia.short_description = "Vista Previa"
