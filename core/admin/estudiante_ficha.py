"""Alta y ficha de edición del estudiante (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin._common import Cliente, WhatsappLog, reverse, redirect  # noqa: F401
from core.admin.estudiantes_crm import org_en_request
from unfold.decorators import action
from core.admin.estudiante_alta_flag import alta_v2_activa
from core.admin.estudiantes_form_plan import (  # noqa: F401
    EstudianteAdminForm,
    guardar_plan_persona,
    plan_persona_actual,
)
from core.admin.estudiantes_listado import ordenes_studio


class EstudianteFichaMixin:
    def get_fieldsets(self, request, obj=None):
        if alta_v2_activa():
            from core.admin.estudiante_alta import FIELDSETS_V2, FIELDSETS_V2_EDICION
            return FIELDSETS_V2_EDICION if obj is not None else FIELDSETS_V2
        if obj is None:
            return (
                ('Identificación y contacto', {
                    'fields': (
                        'tipo_documento', 'cedula', 'nombre', 'telefono',
                        'plan_persona', 'cliente', 'activo',
                    ),
                    'description': 'Documento único; teléfono WhatsApp, plan de esta persona y organización.',
                }),
                ('Inscripción a curso', {
                    'fields': ('cursos_a_inscribir',),
                    'description': (
                        'Marque el curso al que entra este estudiante. '
                        'Si eligió Cliente arriba, verá los cursos de esa org.'
                    ),
                }),
                ('Ubicación y perfil', {
                    'classes': ('collapse',),
                    'fields': (
                        'municipio', 'departamento', 'ubicacion_detalle',
                        'genero', 'edad', 'rango_edad',
                        'rural_disperso', 'pdet', 'consentimiento_impacto',
                        'consentimiento_impacto_en', 'consentimiento_impacto_acudiente',
                        'area_unidad_ha',
                    ),
                }),
            )
        return self.fieldsets

    def save_model(self, request, obj, form, change):
        telefono_anterior = ''
        if change and obj.pk:
            telefono_anterior = (
                Estudiante.objects.filter(pk=obj.pk).values_list('telefono', flat=True).first() or ''
            )
        super().save_model(request, obj, form, change)
        guardar_plan_persona(
            obj, form.cleaned_data.get('plan_persona', ''), telefono_anterior,
        )
        if alta_v2_activa():
            grupo = form.cleaned_data.get('grupo')
            if grupo is not None:
                grupo.estudiantes.add(obj)
            if form.cleaned_data.get('enviar_bienvenida'):
                from core.admin.estudiante_bienvenida import enviar_bienvenida_alta
                resultado = enviar_bienvenida_alta(
                    obj, form.cleaned_data.get('cursos_a_inscribir'),
                )
                if resultado['ok']:
                    self.message_user(
                        request, 'Bienvenida enviada por WhatsApp.', level=messages.SUCCESS,
                    )
                else:
                    self.message_user(
                        request,
                        f'El estudiante se guardó. La bienvenida no salió: {resultado["motivo"]}',
                        level=messages.WARNING,
                    )
        cursos = form.cleaned_data.get('cursos_a_inscribir')
        if not cursos:
            return
        from core.curso.inscripcion_curso import inscribir_estudiante_en_curso

        nuevos = 0
        for curso in cursos:
            _prog, creado = inscribir_estudiante_en_curso(obj, curso)
            if creado:
                nuevos += 1
        if nuevos:
            self.message_user(
                request,
                f'Inscrito en {nuevos} curso(s).',
                level=messages.SUCCESS,
            )

    def get_urls(self):
        """Agregar URL personalizada para importar estudiantes"""
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path('importar/', self.admin_site.admin_view(self.importar_estudiantes_view), name='core_estudiante_importar'),
            path('exportar-plantilla/', self.admin_site.admin_view(self.exportar_plantilla_importacion), name='core_estudiante_exportar_plantilla'),
            path('alta/contexto/', self.admin_site.admin_view(self.alta_contexto_view), name='core_estudiante_alta_contexto'),
            path('alta/documento/', self.admin_site.admin_view(self.alta_documento_view), name='core_estudiante_alta_documento'),
            path('alta/telefono/', self.admin_site.admin_view(self.alta_telefono_view), name='core_estudiante_alta_telefono'),
        ]
        return custom_urls + urls

    def get_actions_list(self, request):
        acciones = super().get_actions_list(request)
        if alta_v2_activa():
            return acciones
        return [
            accion for accion in acciones
            if not str(getattr(accion, 'path', '')).endswith('importar-excel')
        ]

    def get_form(self, request, obj=None, **kwargs):
        if alta_v2_activa():
            from core.admin.estudiante_alta import EstudianteAdminFormV2
            kwargs['form'] = EstudianteAdminFormV2
        return super().get_form(request, obj, **kwargs)

    def get_autocomplete_fields(self, request):
        if alta_v2_activa():
            return ('cliente',)
        return ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if alta_v2_activa() and db_field.name == 'cliente':
            from core.admin.estudiante_alta import ClienteAltaAutocomplete
            kwargs['widget'] = ClienteAltaAutocomplete(
                db_field, self.admin_site, using=kwargs.get('using'),
            )
        field = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if alta_v2_activa() and db_field.name == 'cliente' and field is not None:
            field.empty_label = 'Sin organización (B2C)'
        return field

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        if alta_v2_activa():
            org = org_en_request(request.GET)
            if isinstance(org, int):
                initial['cliente'] = org
        return initial

    @action(description='Importar varios desde Excel', url_path='importar-excel')
    def importar_varios_excel(self, request):
        return redirect('admin:core_estudiante_importar')

    def alta_contexto_view(self, request):
        from core.admin.estudiante_alta import vista_contexto
        return vista_contexto(request)

    def alta_documento_view(self, request):
        from core.admin.estudiante_alta import vista_documento
        return vista_documento(request)

    def alta_telefono_view(self, request):
        from core.admin.estudiante_alta import vista_telefono
        return vista_telefono(request)

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        extra_context = extra_context or {}
        previo_tpl = self.change_form_template
        previo_cond = getattr(self, 'conditional_fields', None)
        if alta_v2_activa():
            from core.admin.estudiante_alta import resumen_panel
            from core.admin.estudiante_bienvenida import hay_plantilla_bienvenida
            self.change_form_template = 'admin/core/estudiante/change_form_v2.html'
            self.conditional_fields = {'grupo': 'cliente'}
            obj = self.get_object(request, object_id) if object_id else None
            org = getattr(obj, 'cliente', None) if obj else None
            if org is None:
                marca = org_en_request(request.GET)
                if isinstance(marca, int):
                    org = Cliente.objects.filter(pk=marca).first()
            grupo = None
            if obj is not None and org is not None:
                grupo = (
                    obj.grupos.filter(activo=True, cliente=org)
                    .order_by('-fecha_creacion', '-id')
                    .first()
                )
            if grupo is None and org is not None:
                activos = GrupoEstudiantes.objects.filter(cliente=org, activo=True)
                if activos.count() == 1:
                    grupo = activos.first()
            panel = resumen_panel(obj, org, grupo, [])
            if obj is not None:
                cursos = [
                    p.curso.nombre
                    for p in ProgresoEstudiante.objects.filter(estudiante=obj).select_related('curso')
                    if p.curso_id
                ]
                panel['cursos'] = ', '.join(cursos) if cursos else 'Sin curso por ahora'
            else:
                panel['cursos'] = 'Sin curso por ahora'
            extra_context['eki_hay_bienvenida'] = hay_plantilla_bienvenida()
            extra_context['eki_drip'] = (
                '1' if org and org.drip_modulos_solo_estudiantes_listados else '0'
            )
            extra_context['eki_panel'] = panel
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        finally:
            self.change_form_template = previo_tpl
            if previo_cond is None and hasattr(self, 'conditional_fields'):
                del self.conditional_fields
            elif previo_cond is not None:
                self.conditional_fields = previo_cond

    def change_view(self, request, object_id, form_url='', extra_context=None):
        extra_context = extra_context or {}
        obj = self.get_object(request, object_id)
        if obj:
            from django.urls import reverse

            from core.models import ProgresoEstudiante, WhatsappLog
            from core.puentes import contexto_identidad_org

            extra_context.update(contexto_identidad_org(getattr(obj, 'cliente', None)))
            extra_context['eki_est_inicial'] = (obj.nombre or '?').strip()[:1].upper()
            progresos = (
                ProgresoEstudiante.objects.filter(estudiante=obj)
                .select_related('curso', 'modulo_actual')
                .order_by('-fecha_ultimo_avance', '-fecha_inicio')[:6]
            )
            extra_context['eki_est_progresos'] = [
                {
                    'curso': p.curso.nombre if p.curso_id else '—',
                    'pct': int(round(p.porcentaje_avance() or 0)),
                    'modulo': (
                        f'M{p.modulo_actual.numero}'
                        if p.modulo_actual_id and p.modulo_actual
                        else '—'
                    ),
                    'completado': p.completado,
                }
                for p in progresos
            ]
            ultimo = (
                WhatsappLog.objects.filter(telefono=obj.telefono)
                .order_by('-fecha')
                .first()
            )
            if ultimo is None and obj.pk:
                ultimo = (
                    WhatsappLog.objects.filter(estudiante_id=obj.pk)
                    .order_by('-fecha')
                    .first()
                )
            extra_context['eki_est_ultimo_wa'] = ultimo
            extra_context['eki_est_conv_url'] = (
                reverse('conversaciones')
                + f'?estudiante={obj.pk}'
            )
            extra_context['eki_est_ordenes'] = ordenes_studio(obj)
        return super().change_view(request, object_id, form_url, extra_context=extra_context)
