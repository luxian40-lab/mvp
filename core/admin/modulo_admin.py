"""Administración de módulos (R6, extraído de cursos.py)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.cursos import (
    aplicar_clase_simple_desde_form,
    sembrar_plantilla_modulo,
)
from core.admin.modulo_inlines import (
    ModuloAdminForm,
    PasoModuloInline,
    SeccionModuloInline,
)
from core.curso.orden_bloques import (
    intercambiar_orden,
    preparar_ordenes_temporales,
    renumerar_orden_1_based,
)
from unfold.decorators import action


@admin.register(Modulo)
class ModuloAdmin(admin.ModelAdmin):
    """Administración de módulos"""
    form = ModuloAdminForm
    change_form_template = 'admin/core/modulo/change_form.html'
    change_list_template = 'admin/core/modulo/change_list.html'
    list_before_template = 'admin/core/modulo/list_before.html'
    class Media:
        css = {
            'all': ('admin/css/modulo_whatsapp_bloques.css',),
        }
        js = ('admin/js/eki_modulo_jump.js',)

    # Listado: org primero para no abrir el curso a ciegas. ≤6 columnas.
    list_display = (
        'numero_titulo',
        'org_nombre',
        'curso',
        'publicado_wa_badge',
        'module_builder_link',
        'pasos_activos_count',
    )
    list_filter = ('curso__cliente', 'publicado_wa', 'modo_entrega')
    list_filter_submit = True
    search_fields = ('titulo', 'descripcion', 'curso__nombre', 'curso__cliente__nombre')
    list_select_related = ('curso', 'curso__cliente')
    list_per_page = 50
    ordering = ['curso__nombre', 'numero']
    autocomplete_fields = ('curso',)
    readonly_fields = ('guia_microcontenidos_whatsapp', 'course_engine_voz_preview')
    inlines = [SeccionModuloInline, PasoModuloInline]
    actions = [
        'enviar_archivos_multimedia',
        'ver_archivos_multimedia',
        'renumerar_modulos',
        'activar_videos_wa_listos',
    ]
    actions_detail = ['abrir_module_builder']

    def _es_vista_indice(self, request) -> bool:
        """La entrada muestra cursos. La tabla de módulos aparece al abrir uno o al buscar."""
        if (request.GET.get('q') or '').strip():
            return False
        if request.GET.get('curso__id__exact'):
            return False
        for key in request.GET:
            if key.startswith('publicado_wa') or key.startswith('modo_entrega'):
                return False
        return True

    def _indice_cursos(self, request):
        from django.db.models import Count, Exists, OuterRef, Q

        pasos_on = PasoModulo.objects.filter(
            modulo_id=OuterRef('pk'),
            activo=True,
            seccion__activa=True,
        )
        mods = Modulo.objects.annotate(tiene_pasos=Exists(pasos_on))
        cliente_id = request.GET.get('curso__cliente__id__exact') or ''
        if cliente_id.isdigit():
            mods = mods.filter(curso__cliente_id=int(cliente_id))
        filas = (
            mods.values('curso_id', 'curso__nombre', 'curso__cliente__nombre')
            .annotate(
                total=Count('id'),
                activos_wa=Count('id', filter=Q(publicado_wa=True)),
                borrador=Count('id', filter=Q(tiene_pasos=False)),
            )
            .order_by('curso__cliente__nombre', 'curso__nombre')
        )
        salida = []
        for fila in filas:
            params = request.GET.copy()
            params.pop('p', None)
            params['curso__id__exact'] = str(fila['curso_id'])
            salida.append({
                'curso_id': fila['curso_id'],
                'curso': fila['curso__nombre'],
                'org': fila['curso__cliente__nombre'] or '—',
                'total': fila['total'],
                'activos_wa': fila['activos_wa'],
                'borrador': fila['borrador'],
                'url': '?' + params.urlencode(),
            })
        return salida

    def _url_sin_curso(self, request) -> str:
        params = request.GET.copy()
        params.pop('curso__id__exact', None)
        params.pop('p', None)
        encoded = params.urlencode()
        return f'?{encoded}' if encoded else '?'

    def changelist_view(self, request, extra_context=None):
        extra = dict(extra_context or {})
        if self._es_vista_indice(request):
            extra['modulos_por_curso'] = self._indice_cursos(request)
        else:
            extra['modulos_por_curso'] = None
            extra['modulo_volver_cursos'] = self._url_sin_curso(request)
            curso_id = request.GET.get('curso__id__exact') or ''
            if curso_id.isdigit():
                extra['modulo_curso_nombre'] = (
                    Curso.objects.filter(pk=int(curso_id)).values_list('nombre', flat=True).first()
                )
        return super().changelist_view(request, extra_context=extra)

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                '<int:modulo_id>/preview-voz/',
                self.admin_site.admin_view(self.preview_voz_modulo_view),
                name='core_modulo_preview_voz',
            ),
            path(
                '<int:modulo_id>/publicar/confirmar/',
                self.admin_site.admin_view(self.publicar_modulo_confirmar_view),
                name='core_modulo_publicar_confirmar',
            ),
            path(
                '<int:modulo_id>/publicar/',
                self.admin_site.admin_view(self.publicar_modulo_view),
                name='core_modulo_publicar',
            ),
            path(
                '<int:modulo_id>/validar-qa/',
                self.admin_site.admin_view(self.validar_qa_modulo_view),
                name='core_modulo_validar_qa',
            ),
            path(
                '<int:modulo_id>/activar-videos-listos/',
                self.admin_site.admin_view(self.activar_videos_listos_view),
                name='core_modulo_activar_videos_listos',
            ),
            path(
                '<int:modulo_id>/mover/<str:kind>/<int:obj_id>/<str:direction>/',
                self.admin_site.admin_view(self.mover_bloque_view),
                name='core_modulo_mover_bloque',
            ),
            path(
                '<int:modulo_id>/mover/<str:kind>/<int:obj_id>/<str:direction>',
                self.admin_site.admin_view(self.mover_bloque_view),
            ),
        ]
        return custom + urls

    def preview_voz_modulo_view(self, request, modulo_id):
        from core.admin.course_engine_voice import preview_voz_modulo_view
        return preview_voz_modulo_view(request, modulo_id)

    def course_engine_voz_preview(self, obj):
        from django.urls import reverse

        from core.admin.course_engine_voice import html_boton_preview_voz
        from core.course_engine.voice_config import resolver_voice_label_modulo

        if not obj or not obj.pk:
            return mark_safe('<p style="color:#666;margin:0;">Guarde el modulo para probar la voz.</p>')
        url = reverse('admin:core_modulo_preview_voz', args=[obj.pk])
        vid = obj.get_course_engine_voice_id()
        label = resolver_voice_label_modulo(obj)
        return html_boton_preview_voz(
            preview_url=url, voice_id=vid, label=label,
            curso_or_modulo_id=obj.pk, es_modulo=True,
        )
    course_engine_voz_preview.short_description = 'Prueba QA'

    def publicar_modulo_confirmar_view(self, request, modulo_id):
        from core.admin_vistas.views_publicar_confirmar import publicar_confirmar_view

        return publicar_confirmar_view(
            request, modulo_id, self.admin_site.each_context(request),
        )

    def publicar_modulo_view(self, request, modulo_id):
        from core.curso.modulo_publicacion import (
            evaluar_checklist_publicacion_detalle,
            publicar_modulo_wa,
        )

        modulo = Modulo.objects.select_related('curso').filter(pk=modulo_id).first()
        if not modulo:
            messages.error(request, 'Módulo no encontrado.')
            return redirect('admin:core_modulo_changelist')
        if not request.user.has_perm('core.change_modulo'):
            messages.error(request, 'Sin permiso para publicar módulos.')
            return redirect('admin:core_modulo_change', modulo_id)
        if request.method == 'POST':
            ok, errores = publicar_modulo_wa(modulo, usuario=request.user)
            if ok:
                messages.success(
                    request,
                    f'Módulo {modulo.numero} («{modulo.titulo}») publicado para WhatsApp.',
                )
            else:
                messages.error(
                    request,
                    'No se pudo publicar: ' + '; '.join(errores[:3]),
                )
            return redirect('admin:core_modulo_change', modulo_id)
        checklist = evaluar_checklist_publicacion_detalle(modulo)
        return render(
            request,
            'admin/core/modulo/publicar_confirmar.html',
            {
                **self.admin_site.each_context(request),
                'title': 'Publicar en WhatsApp',
                'modulo': modulo,
                'checklist': checklist,
                'builder_url': reverse(
                    'admin_module_builder', kwargs={'modulo_id': modulo.pk}
                ),
            },
        )

    def activar_videos_listos_view(self, request, modulo_id):
        from core.curso.media_pasos_listos import activar_pasos_video_wa_listos, contar_videos_wa_listos_inactivos

        modulo = Modulo.objects.select_related('curso').filter(pk=modulo_id).first()
        if not modulo:
            messages.error(request, 'Módulo no encontrado.')
            return redirect('admin:core_modulo_changelist')
        if not request.user.has_perm('core.change_modulo'):
            messages.error(request, 'Sin permiso para activar videos.')
            return redirect('admin:core_modulo_change', modulo_id)
        n = activar_pasos_video_wa_listos(modulo)
        queda = contar_videos_wa_listos_inactivos(modulo)
        if n:
            messages.success(
                request,
                f'Se activaron {n} video(s) listos para WhatsApp. El bot ya puede enviarlos.',
            )
        else:
            messages.info(request, 'No había videos listos inactivos en este módulo.')
        if queda:
            messages.warning(request, f'Aún quedan {queda} video(s) inactivos.')
        return redirect('admin:core_modulo_change', modulo_id)

    @admin.action(description='Activar videos WA ya listos (inactivos)')
    def activar_videos_wa_listos(self, request, queryset):
        from core.curso.media_pasos_listos import activar_pasos_video_wa_listos

        total = 0
        for modulo in queryset:
            total += activar_pasos_video_wa_listos(modulo)
        self.message_user(
            request,
            f'Se activaron {total} video(s) listos para WhatsApp.',
        )

    def validar_qa_modulo_view(self, request, modulo_id):
        from core.curso.modulo_publicacion import (
            snapshot_modulo_publicacion,
            validar_modulo_qa,
        )
        from core.models import ModuloPublicacionEvent

        modulo = Modulo.objects.select_related('curso').filter(pk=modulo_id).first()
        if not modulo:
            messages.error(request, 'Módulo no encontrado.')
            return redirect('admin:core_modulo_changelist')
        snap = snapshot_modulo_publicacion(modulo)
        qa = validar_modulo_qa(modulo, head_urls=True)
        ModuloPublicacionEvent.objects.create(
            modulo=modulo,
            usuario=request.user,
            accion=ModuloPublicacionEvent.ACCION_QA,
            snapshot_antes=snap,
            snapshot_despues=snap,
            diff_resumen=qa.errores + qa.avisos or ['QA OK — listo para publicar.'],
        )
        if qa.ok:
            messages.success(
                request,
                'QA pre-publicar: OK. '
                + (f'Avisos: {"; ".join(qa.avisos[:2])}' if qa.avisos else ''),
            )
        else:
            messages.error(
                request,
                'QA pre-publicar: ' + '; '.join(qa.errores[:4]),
            )
        return redirect('admin:core_modulo_change', modulo_id)

    def publicado_wa_badge(self, obj):
        if obj.publicado_wa:
            return format_html(
                '<span style="background:#e8f5e9;color:#2e7d32;padding:3px 10px;'
                'border-radius:12px;font-size:11px;font-weight:700;">🟢 Activo WA</span>'
            )
        return format_html(
            '<span style="background:#fff3e0;color:#e65100;padding:3px 10px;'
            'border-radius:12px;font-size:11px;font-weight:700;">⏸ Pausado WA</span>'
        )
    publicado_wa_badge.short_description = 'WhatsApp'

    def change_view(self, request, object_id, form_url='', extra_context=None):
        avanzado = request.GET.get('avanzado') == '1' or request.GET.get('legacy') == '1'
        from core.curso.modulo_authoring_mode import (
            MODO_BUILDER,
            MODO_CLASE,
            resolver_modo_desde_request,
            set_modulo_modo,
        )
        from core.curso.module_builder import module_builder_habilitado_para_curso

        obj_preview = self.get_object(request, object_id)
        modo = resolver_modo_desde_request(request, object_id, default=MODO_CLASE)
        if obj_preview:
            set_modulo_modo(request, object_id, modo)
        if (
            request.method == 'GET'
            and not avanzado
            and modo == MODO_BUILDER
            and obj_preview
            and module_builder_habilitado_para_curso(getattr(obj_preview, 'curso', None), request)
        ):
            return redirect('admin_module_builder', modulo_id=obj_preview.pk)
        extra_context = extra_context or {}
        obj = self.get_object(request, object_id)
        if obj:
            from django.urls import reverse

            from core.curso.module_builder import module_builder_habilitado_para_curso
            from core.puentes import contexto_identidad_org

            curso = getattr(obj, 'curso', None)
            extra_context.update(contexto_identidad_org(getattr(curso, 'cliente', None)))
            extra_context['eki_mod_inicial'] = str(getattr(obj, 'numero', '') or 'M')[:1]
            extra_context['eki_mod_builder_url'] = reverse(
                'admin_module_builder',
                args=[obj.pk],
            )
            extra_context['eki_mod_builder_ok'] = module_builder_habilitado_para_curso(
                curso,
                request,
            )
            extra_context['eki_mod_pasos'] = PasoModulo.objects.filter(
                modulo=obj,
                activo=True,
            ).count()
            from core.curso.modulo_publicacion import (
                evaluar_checklist_publicacion_detalle,
                listar_problemas_media_modulo,
            )

            chk = evaluar_checklist_publicacion_detalle(obj)
            media_problemas = listar_problemas_media_modulo(obj)
            extra_context['eki_mod_publicacion'] = {
                'publicado': bool(obj.publicado_wa),
                'checklist_ok': chk.ok,
                'errores': chk.errores,
                'avisos': chk.avisos,
                'publicar_url': reverse('admin:core_modulo_publicar', args=[obj.pk]),
                'validar_qa_url': reverse('admin:core_modulo_validar_qa', args=[obj.pk]),
            }
            extra_context['eki_mod_media_problemas'] = media_problemas
            extra_context['eki_modo_clase'] = (modo == MODO_CLASE and not avanzado)
            extra_context['eki_mod_avanzado_url'] = reverse(
                'admin:core_modulo_change', args=[obj.pk]
            ) + '?avanzado=1'
            from core.curso.media_encode_async import estado_encode_modulo

            extra_context['eki_mod_encode'] = estado_encode_modulo(obj)
            extra_context['eki_mod_switch_clase_url'] = reverse(
                'admin:core_modulo_change', args=[obj.pk]
            ) + '?modo=clase'
            extra_context['eki_mod_switch_builder_url'] = extra_context['eki_mod_builder_url']
            if not extra_context['eki_mod_builder_ok']:
                extra_context['eki_mod_switch_builder_url'] = reverse(
                    'admin:core_modulo_change', args=[obj.pk]
                ) + '?modo=builder'
            extra_context['eki_mod_activar_videos_url'] = reverse(
                'admin:core_modulo_activar_videos_listos', args=[obj.pk]
            )
            from core.curso.media_pasos_listos import contar_videos_wa_listos_inactivos

            extra_context['eki_mod_n_videos_inactivos'] = contar_videos_wa_listos_inactivos(obj)
            from core.models import ModuloPublicacionEvent

            extra_context['eki_mod_pub_eventos'] = list(
                ModuloPublicacionEvent.objects.filter(modulo=obj).select_related('usuario')[:8]
            )
        return super().change_view(request, object_id, form_url, extra_context=extra_context)

    def get_form(self, request, obj=None, change=False, **kwargs):
        kwargs.pop('fields', None)
        kwargs.pop('exclude', None)
        return ModuloAdminForm

    @action(
        description='Module Builder',
        url_path='abrir-module-builder',
        icon='view_timeline',
    )
    def abrir_module_builder(self, request, object_id):
        """Botón arriba del change form → canvas Module Builder."""
        from core.curso.module_builder import module_builder_habilitado_para_curso

        modulo = Modulo.objects.select_related('curso').filter(pk=object_id).first()
        curso = modulo.curso if modulo else None
        if not module_builder_habilitado_para_curso(curso, request):
            messages.error(
                request,
                'Module Builder desactivado para este curso. Active EKI_MODULE_BUILDER_BETA=1, '
                'use ?builder=1 como superusuario, o añada el curso a EKI_MODULE_BUILDER_CURSOS.',
            )
            return redirect(f'/admin/core/modulo/{object_id}/change/')
        return redirect('admin_module_builder', modulo_id=int(object_id))

    def has_abrir_module_builder_permission(self, request, object_id=None):
        from core.curso.module_builder import (
            module_builder_habilitado,
            module_builder_habilitado_para_curso,
        )

        if not request.user.is_staff:
            return False
        if object_id:
            modulo = Modulo.objects.select_related('curso').filter(pk=object_id).first()
            curso = modulo.curso if modulo else None
            return module_builder_habilitado_para_curso(curso, request)
        return module_builder_habilitado(request)

    def module_builder_link(self, obj):
        from core.curso.module_builder import module_builder_habilitado_para_curso

        curso = getattr(obj, 'curso', None) if obj else None
        if not obj or not obj.pk or not module_builder_habilitado_para_curso(curso):
            return '—'
        return format_html(
            '<a href="/admin/module-builder/{}/" style="font-weight:600;color:#6b6575;">'
            'Module Builder (legado)</a>',
            obj.pk,
        )
    module_builder_link.short_description = 'Builder legado'

    def mover_bloque_view(self, request, modulo_id, kind, obj_id, direction):
        """↑↓ de secciones / pasos / multimedia sin salir del change del módulo."""
        from core.models import ArchivoModulo

        if not self.has_change_permission(request):
            raise PermissionDenied

        kind_map = {
            'seccion': SeccionModulo,
            'paso': PasoModulo,
            'archivo': ArchivoModulo,
        }
        model = kind_map.get(kind)
        if model is None or direction not in ('up', 'down'):
            messages.error(request, 'Movimiento no válido.')
            return redirect('admin:core_modulo_change', modulo_id)

        try:
            modulo = Modulo.objects.get(pk=modulo_id)
            obj = model.objects.get(pk=obj_id, modulo_id=modulo.pk)
        except (Modulo.DoesNotExist, model.DoesNotExist):
            messages.error(request, 'Bloque no encontrado.')
            return redirect('admin:core_modulo_changelist')

        if intercambiar_orden(obj, direction):
            messages.success(request, 'Orden actualizado.')
        else:
            messages.info(request, 'Ya está al extremo; no hay cambio.')
        return redirect('admin:core_modulo_change', modulo_id)

    def get_inline_instances(self, request, obj=None):
        """Alta y modo clase: sin Estructura/Materiales. ?avanzado=1 las muestra."""
        from core.curso.modulo_authoring_mode import MODO_CLASE, resolver_modo_desde_request

        avanzado = request.GET.get('avanzado') == '1' or request.GET.get('legacy') == '1'
        modo = resolver_modo_desde_request(
            request, getattr(obj, 'pk', None), default=MODO_CLASE
        )
        tiene_partes = bool(
            obj and (
                getattr(obj, 'modo_entrega', None) == Modulo.MODO_ENTREGA_PASOS
                or obj.pasos.exists()
            )
        )
        if obj is None or (modo == MODO_CLASE and not avanzado and not tiene_partes):
            return []
        instances = []
        for inline_class in self.inlines:
            instances.append(inline_class(self.model, self.admin_site))
        return instances

    def get_fieldsets(self, request, obj=None):
        from core.curso.modulo_authoring_mode import MODO_CLASE, resolver_modo_desde_request

        if obj is None:
            # Alta: un solo bloque visible. El resto usa defaults del modelo (no POST vacío).
            return (
                (
                    'Clase',
                    {
                        'fields': (
                            'guia_microcontenidos_whatsapp',
                            'modo_creacion',
                            'curso',
                            'numero',
                            'titulo',
                            'clase_texto',
                            'clase_archivo',
                            'clase_url',
                            'clase_media_actual',
                            'clase_activo',
                        ),
                    },
                ),
            )
        avanzado = request.GET.get('avanzado') == '1' or request.GET.get('legacy') == '1'
        modo = resolver_modo_desde_request(request, obj.pk, default=MODO_CLASE)
        if modo == MODO_CLASE and not avanzado:
            return self._fieldsets_modo_clase()
        return super().get_fieldsets(request, obj)

    def _fieldsets_modo_clase(self):
        """Clase abierta; Course Engine / más opciones colapsados (siguen en el POST)."""
        out = []
        for name, opts in self.fieldsets:
            opts = dict(opts)
            classes = [c for c in (opts.get('classes') or []) if c != 'tab']
            if name != 'Clase' and 'collapse' not in classes:
                classes.append('collapse')
            opts['classes'] = tuple(classes)
            out.append((name, opts))
        return tuple(out)

    def render_change_form(self, request, context, add=False, change=False, form_url='', obj=None):
        """El campo que falla puede estar en una pestaña cerrada o en un inline:
        sin esto el operador solo ve «corrija los errores» y no sabe dónde."""
        if request.method == 'POST':
            detalles = self._detalle_errores_formulario(context)
            if detalles:
                logger.warning(
                    '[modulo-admin] guardado rechazado modulo=%s errores=%s',
                    getattr(obj, 'pk', None),
                    ' | '.join(detalles),
                )
                messages.error(
                    request,
                    'No se guardó. ' + ' | '.join(detalles[:6]),
                )
        return super().render_change_form(
            request, context, add=add, change=change, form_url=form_url, obj=obj
        )

    @staticmethod
    def _detalle_errores_formulario(context) -> list:
        detalles = []
        form = getattr(context.get('adminform'), 'form', None)
        if form is not None:
            for campo, errores in form.errors.items():
                field = form.fields.get(campo)
                etiqueta = getattr(field, 'label', None) or campo
                if campo == '__all__':
                    etiqueta = 'Módulo'
                detalles.append(f'{etiqueta}: {" ".join(str(e) for e in errores)}')
        for inline in context.get('inline_admin_formsets') or []:
            formset = inline.formset
            nombre = formset.model._meta.verbose_name
            for err in formset.non_form_errors():
                detalles.append(f'{nombre}: {err}')
            for i, errores in enumerate(formset.errors or []):
                for campo, msgs in (errores or {}).items():
                    detalles.append(f'{nombre} #{i + 1} · {campo}: {" ".join(msgs)}')
        return detalles

    def save_model(self, request, obj, form, change):
        if not change:
            obj.publicado_wa = False
        if not (obj.descripcion or '').strip():
            obj.descripcion = (obj.titulo or 'Módulo').strip() or 'Módulo'
        super().save_model(request, obj, form, change)
        from core.curso.modulo_authoring_mode import resolver_modo_desde_request, set_modulo_modo

        modo = resolver_modo_desde_request(request, obj.pk, default='clase')
        set_modulo_modo(request, obj.pk, modo)

    def get_changeform_initial_data(self, request):
        data = super().get_changeform_initial_data(request)
        data.setdefault('modo_entrega', Modulo.MODO_ENTREGA_PASOS)
        return data

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if not change:
            created = sembrar_plantilla_modulo(form.instance)
            if created['seccion'] or created['pasos']:
                bits = []
                if created['seccion']:
                    bits.append('1 bloque')
                if created['pasos']:
                    bits.append(f'{created["pasos"]} micro(s)')
                self.message_user(
                    request,
                    'Plantilla: ' + ' + '.join(bits) + '. En Clase: archivo → Activar → Guardar.',
                    level=messages.INFO,
                )
        paso = aplicar_clase_simple_desde_form(form, formsets=formsets)
        async_res = getattr(form, '_clase_pending_media_async', None)
        if paso and async_res:
            from core.curso.media_encode_async import (
                aplicar_resultado_upload_async,
                mensaje_upload_media,
            )

            aplicar_resultado_upload_async(
                async_res,
                paso.pk,
                carpeta=async_res.get('carpeta') or 'modulos/pasos',
                prefix=async_res.get('prefix') or f'modulo_{form.instance.pk}',
            )
            self.message_user(
                request,
                mensaje_upload_media(async_res),
                level=messages.INFO,
            )
        elif paso and (
            getattr(form, '_clase_pending_media_url', None)
            or (form.cleaned_data.get('clase_url') or '').strip()
        ):
            self.message_user(
                request,
                f'Material de clase listo. URL: {paso.media_url[:120]}'
                + ('…' if len(paso.media_url or '') > 120 else ''),
                level=messages.SUCCESS,
            )

    def add_view(self, request, form_url='', extra_context=None):
        """Con la interfaz nueva, Nuevo abre el constructor. Sin ella, el alta Unfold."""
        from django.conf import settings

        if not getattr(settings, 'EKI_MODULE_BUILDER_UI_V2', False):
            return super().add_view(request, form_url, extra_context)
        from django.core.exceptions import PermissionDenied

        if not self.has_add_permission(request):
            raise PermissionDenied
        if request.method == 'POST':
            return self._crear_modulo_y_abrir_constructor(request)
        return self._pantalla_alta_constructor(request)

    def _pantalla_alta_constructor(self, request, *, error='', titulo='', curso_id=''):
        from django.shortcuts import render

        from core.models import Curso

        context = {
            **self.admin_site.each_context(request),
            'title': 'Nuevo módulo',
            'cursos': Curso.objects.order_by('nombre'),
            'error': error,
            'titulo': titulo,
            'curso_id': str(curso_id or ''),
            'opts': self.model._meta,
        }
        return render(request, 'admin/core/modulo/alta_constructor.html', context)

    def _crear_modulo_y_abrir_constructor(self, request):
        from django.db.models import Max
        from django.shortcuts import redirect

        from core.models import Curso
        from core.curso.modulo_authoring_mode import MODO_BUILDER, set_modulo_modo

        curso_id = (request.POST.get('curso') or '').strip()
        titulo = (request.POST.get('titulo') or '').strip()
        curso = None
        if curso_id.isdigit():
            curso = Curso.objects.filter(pk=int(curso_id)).first()
        if curso is None:
            return self._pantalla_alta_constructor(
                request,
                error='Elija el curso.',
                titulo=titulo,
                curso_id=curso_id,
            )
        if not titulo:
            return self._pantalla_alta_constructor(
                request,
                error='Escriba el nombre del módulo.',
                titulo=titulo,
                curso_id=curso_id,
            )
        ultimo = self.model.objects.filter(curso=curso).aggregate(m=Max('numero'))['m']
        modulo = self.model(
            curso=curso,
            numero=int(ultimo or 0) + 1,
            titulo=titulo[:200],
            descripcion=titulo[:200],
            contenido='',
            publicado_wa=False,
        )
        modulo._eki_skip_contenido_model_clean = True
        modulo.save()
        sembrar_plantilla_modulo(modulo)
        set_modulo_modo(request, modulo.pk, MODO_BUILDER)
        self.message_user(
            request,
            'Módulo creado. Siga en el constructor.',
            level=messages.SUCCESS,
        )
        return redirect('admin_module_builder', modulo_id=modulo.pk)

    def response_add(self, request, obj, post_url_continue=None):
        """Tras crear: CRUD Unfold (clase) por defecto; Builder solo si lo eligió y está ON."""
        if '_addanother' in request.POST:
            return super().response_add(request, obj, post_url_continue)
        return self._redirigir_tras_guardar_modulo(request, obj, creado=True)

    def response_change(self, request, obj):
        """Tras guardar: no forzar Builder. _continue / _addanother = super()."""
        if '_addanother' in request.POST or '_continue' in request.POST:
            return super().response_change(request, obj)
        return self._redirigir_tras_guardar_modulo(request, obj, creado=False)

    def _redirigir_tras_guardar_modulo(self, request, obj, *, creado: bool):
        from core.curso.modulo_authoring_mode import (
            MODO_BUILDER,
            MODO_CLASE,
            resolver_modo_desde_request,
            set_modulo_modo,
        )
        from core.curso.module_builder import module_builder_habilitado_para_curso

        modo = resolver_modo_desde_request(request, obj.pk, default=MODO_CLASE)
        builder_ok = module_builder_habilitado_para_curso(getattr(obj, 'curso', None), request)
        if modo == MODO_BUILDER and not builder_ok:
            self.message_user(
                request,
                'Module Builder no está habilitado para este curso. Queda en clase rápida.',
                level=messages.WARNING,
            )
            modo = MODO_CLASE
        set_modulo_modo(request, obj.pk, modo)
        if modo == MODO_BUILDER and builder_ok:
            self.message_user(
                request,
                'Módulo creado. Arme secciones y micros en el Module Builder.'
                if creado
                else 'Guardado. Puede seguir en el Module Builder.',
                level=messages.SUCCESS,
            )
            return redirect('admin_module_builder', modulo_id=obj.pk)
        self.message_user(
            request,
            'Módulo creado. En Clase: texto + archivo → Activar → Guardar.'
            if creado
            else 'Guardado.',
            level=messages.SUCCESS,
        )
        return redirect(f"{reverse('admin:core_modulo_change', args=[obj.pk])}?modo=clase")

    def ver_curso_link(self, obj):
        """Link directo al curso padre"""
        url = reverse('admin:core_curso_change', args=[obj.curso.id])
        return format_html('<a href="{}" style="color:#2196F3;">Ver curso</a>', url)
    ver_curso_link.short_description = "Curso"

    @admin.display(description='')
    def guia_microcontenidos_whatsapp(self, obj):
        """Guía Clase simple + prefs para JS (tab por defecto)."""
        prefer = '1'
        modo_clases = '0'
        if obj and obj.pk and obj.curso_id:
            modo_clases = '1' if obj.curso.es_modo_clases() else '0'
            prefer = '1' if (obj.curso.es_modo_clases() or obj.pasos.count() <= 1) else '0'
        return format_html(
            '<div class="eki-modulo-guia" id="eki-modulo-prefs" '
            'data-default-tab="clase" data-prefer-simple="{}" data-modo-clases="{}">'
            '<p class="eki-modulo-guia__line">'
            '<b>Subir:</b> archivo → Active → <b>Guardar</b>. '
            'El video lo comprimen 2 workers; puede tardar varios minutos. '
            'No publiques hasta el semáforo verde. Varios micros: «Armar por partes».'
            '</p>'
            '</div>',
            prefer,
            modo_clases,
        )

    def save_formset(self, request, form, formset, change):
        """Drag Unfold escribe orden 0..n; UniqueConstraint (modulo, orden) exige temp + renúmero 1..n."""
        models_con_unique = (SeccionModulo, PasoModulo)
        if formset.model in models_con_unique and form.instance.pk:
            with transaction.atomic():
                preparar_ordenes_temporales(formset.model, form.instance.pk)
                super().save_formset(request, form, formset, change)
                renumerar_orden_1_based(formset.model, form.instance.pk)
            if formset.model is PasoModulo:
                n_async = 0
                from core.curso.media_encode_async import mensaje_upload_media

                for f in formset.forms:
                    async_res = getattr(f, '_pending_media_async', None)
                    if not async_res or not getattr(f.instance, 'pk', None):
                        continue
                    n_async += 1
                if n_async:
                    self.message_user(
                        request,
                        mensaje_upload_media({'async_encode': True}),
                        level=messages.INFO,
                    )
            return
        super().save_formset(request, form, formset, change)

    fieldsets = (
        (
            'Clase',
            {
                'classes': ['tab'],
                'fields': (
                    'guia_microcontenidos_whatsapp',
                    'curso',
                    'numero',
                    'titulo',
                    'clase_texto',
                    'clase_archivo',
                    'clase_url',
                    'clase_media_actual',
                    'clase_activo',
                ),
                'description': (
                    'Flujo recomendado para Aprende / clases. '
                    'No pegue el nombre del archivo; use Subir material.'
                ),
            },
        ),
        (
            'Course Engine',
            {
                'classes': ['tab'],
                'fields': (
                    'course_engine_tier',
                    'course_engine_voice_id',
                    'course_engine_voice_label',
                    'course_engine_voz_preview',
                    'video_url',
                    'video_archivo',
                    'video_resolucion',
                ),
                'description': (
                    'Tier/voz para generar micro-video del modulo. Vacio = hereda del curso. '
                    'Voice ID = ElevenLabs (voz clonada del cliente o biblioteca).'
                ),
            },
        ),
        (
            'Más opciones',
            {
                'classes': ['tab'],
                'fields': (
                    'descripcion',
                    'modo_entrega',
                    'secciones_por_listo',
                    'facilitador_checkpoint',
                    'tipo_reto_ia',
                    'reto_guia_ia',
                    'contenido',
                    'examen_obligatorio',
                    'puntaje_minimo_aprobacion',
                    'duracion_dias',
                    'habilitado_desde',
                    'publicado_wa',
                ),
                'description': (
                    'Entrega WhatsApp, checkpoint Darío/Claudia (tipo + guía del reto de este módulo), '
                    'texto legacy (solo si no usa Clase/Materiales), examen y calendario.'
                ),
            },
        ),
    )
    
    def modo_entrega_badge(self, obj):
        from core.models import Modulo
        labels = dict(Modulo.MODOS_ENTREGA)
        t = labels.get(obj.modo_entrega, obj.modo_entrega)
        return format_html('<span style="font-size:11px;">{}</span>', t)
    modo_entrega_badge.short_description = 'Entrega'

    def pasos_activos_count(self, obj):
        count = obj.pasos.filter(activo=True, seccion__activa=True).count()
        if count == 0:
            return format_html(
                '<span style="color:#e65100;font-weight:700;">Borrador</span>'
            )
        if obj.modo_entrega == 'pasos' and count == 0:
            return format_html(
                '<span style="color:#c62828;font-weight:bold;">'
                '⚠️ Modo PASOS pero sin pasos activos (count: {})'
                '</span>',
                count,
            )
        return count
    pasos_activos_count.short_description = 'Pasos activos'

    def numero_titulo(self, obj):
        return f"Módulo {obj.numero}: {obj.titulo}"
    numero_titulo.short_description = "Módulo"

    @admin.display(description='Organización', ordering='curso__cliente__nombre')
    def org_nombre(self, obj):
        cli = getattr(obj.curso, 'cliente', None) if obj.curso_id else None
        return cli.nombre if cli else '—'
    
    def examen_badge(self, obj):
        if obj.examen_obligatorio:
            return format_html(
                '<span style="background:#ffebee;color:#c62828;padding:4px 10px;border-radius:12px;font-size:11px;font-weight:600;">🔒 OBLIGATORIO ({0}%)</span>',
                obj.puntaje_minimo_aprobacion
            )
        return format_html('<span style="color:#999;">Sin examen</span>')
    examen_badge.short_description = "Examen"
    
    def archivos_link(self, obj):
        count = obj.archivos_multimedia.filter(activo=True).count()
        if count > 0:
            url = f"/admin/core/archivomodulo/?modulo__id__exact={obj.id}"
            return format_html(
                '<a href="{}" style="background:#e3f2fd;color:#1976d2;padding:4px 10px;border-radius:12px;font-size:11px;font-weight:600;text-decoration:none;">📁 {} archivo(s)</a>',
                url, count
            )
        return format_html('<span style="color:#999;">Sin archivos</span>')
    archivos_link.short_description = "Multimedia"
    
    def tiene_pregunta(self, obj):
        count = obj.preguntas.filter(activa=True).count()
        if count > 0:
            return format_html('<span style="color:green;">✅ {} pregunta(s)</span>', count)
        return format_html('<span style="color:red;">❌ Sin pregunta</span>')
    tiene_pregunta.short_description = "Mini Examen"
    
    def contenido_preview(self, obj):
        preview = obj.contenido[:60] + "..." if len(obj.contenido) > 60 else obj.contenido
        return format_html('<span style="color:#666;font-style:italic;">{}</span>', preview)
    contenido_preview.short_description = "Vista Previa"
    
    def enviar_archivos_multimedia(self, request, queryset):
        """Envía los archivos multimedia de los módulos seleccionados a estudiantes inscritos"""
        from core.canal.envios import enviar_whatsapp_twilio
        import json
        
        enviados = 0
        errores = 0
        
        for modulo in queryset:
            archivos = modulo.archivos_multimedia.filter(activo=True)
            if not archivos.exists():
                continue
            
            # Obtener estudiantes inscritos en el curso
            estudiantes = Estudiante.objects.filter(
                progreso__curso=modulo.curso,
                activo=True
            ).distinct()
            
            for estudiante in estudiantes:
                try:
                    # Mensaje con lista de archivos
                    mensaje = f"📚 *{modulo.titulo}*\n\n"
                    mensaje += f"Tienes {archivos.count()} archivo(s) multimedia disponible(s):\n\n"
                    
                    for i, archivo in enumerate(archivos, 1):
                        icono = {
                            'video': '🎥',
                            'imagen': '🖼️',
                            'infografia': '📊',
                            'pdf': '📄',
                            'audio': '🎵'
                        }.get(archivo.tipo, '📁')
                        
                        mensaje += f"{icono} *{i}. {archivo.titulo}*\n"
                        if archivo.descripcion:
                            mensaje += f"   {archivo.descripcion}\n"
                        
                        if archivo.disponible_offline:
                            url_descarga = f"{request.build_absolute_uri('/media/descargar-archivo/')}{archivo.id}/"
                            mensaje += f"   🔗 Descarga: {url_descarga}\n"
                        
                        if archivo.url_externa:
                            mensaje += f"   🌐 Ver online: {archivo.url_externa}\n"
                        
                        mensaje += "\n"
                    
                    # Enviar por WhatsApp
                    enviar_whatsapp_twilio(estudiante.telefono, mensaje)
                    enviados += 1
                    
                except Exception as e:
                    print(f"Error enviando archivos a {estudiante.telefono}: {e}")
                    errores += 1
        
        self.message_user(
            request,
            f'✅ {enviados} mensaje(s) enviado(s) con archivos multimedia. ❌ {errores} error(es).'
        )
    enviar_archivos_multimedia.short_description = "📤 Enviar archivos multimedia a estudiantes"
    
    @admin.action(description='� Renumerar módulos (1, 2, 3...)')
    def renumerar_modulos(self, request, queryset):
        """Renumera los módulos seleccionados empezando desde 1"""
        # Agrupar por curso
        modulos_por_curso = {}
        for modulo in queryset.order_by('curso', 'numero', 'id'):
            if modulo.curso not in modulos_por_curso:
                modulos_por_curso[modulo.curso] = []
            modulos_por_curso[modulo.curso].append(modulo)
        
        total_renumerados = 0
        for curso, modulos in modulos_por_curso.items():
            for idx, modulo in enumerate(modulos, start=1):
                if modulo.numero != idx:
                    modulo.numero = idx
                    modulo.save()
                    total_renumerados += 1
        
        self.message_user(
            request,
            f"✅ {total_renumerados} módulos renumerados correctamente",
            level='success'
        )
    renumerar_modulos.short_description = "🔢 Renumerar módulos (1, 2, 3...)"
    
    @admin.action(description='�📁 Ver archivos multimedia de módulos')
    def ver_archivos_multimedia(self, request, queryset):
        """Redirige a ver los archivos multimedia de los módulos seleccionados"""
        from django.shortcuts import redirect
        modulo_ids = ','.join(str(m.id) for m in queryset)
        return redirect(f'/admin/core/archivomodulo/?modulo__id__in={modulo_ids}')


