from core.admin._common import *  # noqa: F401,F403
from core.admin.clientes import HabilitacionModuloEstudianteInline
from core.admin.estudiantes_crm import (
    _ESTADO_TEXTO,
    anotar_progresos_lista,
    anotar_ultima_entrada,
    anotar_ultima_nota,
    clasificar_estado,
    filtrar_estado_crm,
    datos_crm,
    filtrar_sin_avanzar,
    firma_nota,
    iniciales,
    org_en_request,
    texto_actividad,
    tono_organizacion,
    clave_crm,
)
from django import forms
from django.db.models import Count, F, Prefetch, Q
from django.utils.html import format_html_join
from io import StringIO
from unfold.decorators import action, display
from unfold.forms import BaseDialogForm
from core.admin.estudiante_alta_flag import alta_v2_activa
from core.canal.planes_linea import PLAN_CHOICES
from core.admin.estudiantes_envio_programado import (  # noqa: F401
    EnvioProgramadoForm,
    EnvioProgramadoInline,
)


from core.admin.estudiantes_form_plan import (  # noqa: F401
    EstudianteAdminForm,
    etiquetas_plan_pagina,
    guardar_plan_persona,
    plan_persona_actual,
)

from core.admin.estudiantes_listado import (  # noqa: F401
    EstadoChatEstudianteFilter,
    EstadoCrmEstudianteFilter,
    NotaEquipoForm,
    SinAvanzarEstudianteFilter,
    TipoOrganizacionEstudianteFilter,
    _html_nota,
    _phone_id_corto,
    clasificar_estudiantes_ventana_meta_24h,
    detalle_progreso,
    elegir_progreso_lista,
    etiqueta_estado_chat,
    ordenes_studio,
    resumen_estudiantes,
)
from core.admin.estudiante_acciones_crm import EstudianteAccionesCrmMixin
from core.admin.estudiante_acciones_whatsapp import EstudianteAccionesWhatsappMixin
from core.admin.estudiante_borrado import EstudianteBorradoMixin
from core.admin.estudiante_columnas_crm import EstudianteColumnasCrmMixin
from core.admin.estudiante_exportar import EstudianteExportarMixin
from core.admin.estudiante_ficha import EstudianteFichaMixin
from core.admin.estudiante_listado_query import EstudianteListadoQueryMixin
from core.admin.estudiante_masivo import EstudianteMasivoMixin
from core.admin.estudiante_importar_legacy import EstudianteImportarLegacyMixin


@admin.register(Estudiante)
class EstudianteAdmin(
    EstudianteImportarLegacyMixin,
    EstudianteAccionesWhatsappMixin,
    EstudianteAccionesCrmMixin,
    EstudianteBorradoMixin,
    EstudianteExportarMixin,
    EstudianteMasivoMixin,
    EstudianteListadoQueryMixin,
    EstudianteFichaMixin,
    EstudianteColumnasCrmMixin,
    admin.ModelAdmin,
):
    """Gestión de estudiantes/campesinos"""
    form = EstudianteAdminForm
    change_form_template = 'admin/core/estudiante/change_form.html'
    inlines = [HabilitacionModuloEstudianteInline]
    list_display = (
        'crm_estudiante',
        'crm_organizacion',
        'crm_plan',
        'crm_curso',
        'crm_estado_chat_espejo',
        'crm_estados_linea',
        'crm_estado',
        'crm_actividad',
    )
    list_display_links = None
    list_before_template = 'admin/estudiante_crm_barra.html'
    list_fullwidth = True
    actions_row = ('crm_abrir_chat', 'crm_diagnosticar', 'crm_anadir_nota')
    # El combo y las pestañas ya filtran. La columna derecha escondía gente al buscar.
    list_filter = (
        CursosEstudianteFilter,
        'cliente',
        SinAvanzarEstudianteFilter,
        EstadoCrmEstudianteFilter,
        EstudianteSinProgresoFilter,
    )
    list_filter_submit = True
    search_fields = ('nombre', 'cedula', 'telefono', 'cliente__nombre')
    search_help_text = 'Buscar por nombre, cédula o WhatsApp. Con 4 dígitos, busca el final del teléfono.'
    list_select_related = ('cliente',)
    list_per_page = 50
    ordering = ('cliente__nombre', 'nombre')

    class Media:
        css = {'all': ('admin/estudiantes_crm.css',)}
    # Primero ops de datos; WhatsApp al final del menú Acciones.
    actions = [
        'asignar_a_grupo_accion',
        'asignar_cliente_masivo',
        'inscribir_curso_masivo',
        'exportar_estudiantes_por_curso',
        'exportar_seleccion_ligera',
        'enviar_mensaje_masivo',
        'enviar_anuncio_grupal',
        'invitar_a_grupo_whatsapp',
        'eliminar_estudiantes_seguro',
    ]
    
    # ✨ AGREGAR BOTÓN DE IMPORTAR EN LA PARTE SUPERIOR
    change_list_template = 'admin/estudiante_changelist.html'
    actions_list = ('importar_varios_excel',)

    fieldsets = (
        ('Identificación y contacto', {
            'fields': (
                'tipo_documento', 'cedula', 'nombre', 'telefono', 'plan_persona', 'cliente', 'activo',
            ),
            'description': 'Documento único; teléfono WhatsApp, plan de esta persona y organización.',
        }),
        ('Inscripción a curso', {
            'fields': ('cursos_a_inscribir', 'mostrar_cursos_inscritos'),
            'description': (
                'Elija el curso aquí al crear o editar (ej. Cenipalma — Clases Aprende). '
                'Para muchos alumnos use Importar Excel (columna Curso).'
            ),
        }),
        ('Ubicación y perfil', {
            'classes': ('collapse',),
            'fields': (
                'municipio', 'departamento', 'ubicacion_detalle', 'genero', 'edad', 'rango_edad',
                'rural_disperso', 'pdet', 'consentimiento_impacto',
                'consentimiento_impacto_en', 'consentimiento_impacto_acudiente', 'area_unidad_ha',
            ),
        }),
    )
    readonly_fields = ('mostrar_cursos_inscritos',)



    def mostrar_cursos_inscritos(self, obj):
        """Muestra los cursos en los que está inscrito el estudiante"""
        progresos = ProgresoEstudiante.objects.filter(estudiante=obj).select_related('curso')
        if not progresos:
            return format_html('<p style="color:#999;">No está inscrito en ningún curso</p>')
        
        html = '<div style="margin-top:10px;">'
        for progreso in progresos:
            porcentaje = progreso.porcentaje_avance()
            color = '#4CAF50' if porcentaje == 100 else '#FF9800' if porcentaje > 0 else '#999'
            html += f'''
                <div style="margin-bottom:15px;padding:10px;background:#f5f5f5;border-radius:5px;">
                    <strong style="color:{color};">📚 {progreso.curso.nombre}</strong><br>
                    <small>Progreso: {porcentaje}%</small>
                    <div style="background:#e0e0e0;height:8px;border-radius:4px;margin-top:5px;">
                        <div style="background:{color};width:{porcentaje}%;height:100%;border-radius:4px;"></div>
                    </div>
                </div>
            '''
        html += '</div>'
        return format_html(html)
    mostrar_cursos_inscritos.short_description = "Cursos"
    
    def cursos_inscritos(self, obj):
        """Muestra cantidad de cursos inscritos"""
        count = ProgresoEstudiante.objects.filter(estudiante=obj).count()
        if count == 0:
            return format_html('<span style="color:#999;">Sin cursos</span>')
        return format_html(
            '<span style="background:#e3f2fd;padding:4px 10px;border-radius:12px;font-size:11px;">{} curso{}</span>',
            count, 's' if count != 1 else ''
        )
    cursos_inscritos.short_description = "📚 Cursos"
    
    def cliente_nombre(self, obj):
        """Organización, o B2C cuando no hay cliente."""
        if obj.cliente_id and obj.cliente:
            return obj.cliente.nombre
        return format_html(
            '<span class="eki-est-b2c" title="Sin organización · eki Studio">B2C</span>',
        )
    cliente_nombre.short_description = "Organización"
    cliente_nombre.admin_order_field = 'cliente__nombre'

    def estudiante_celda(self, obj):
        if not obj or not obj.pk:
            return '—'
        ficha = reverse('admin:core_estudiante_change', args=[obj.pk])
        return format_html(
            '<a class="eki-est-nombre" href="{}">{}</a>'
            '<div class="eki-est-meta">{} · +{}</div>',
            ficha,
            obj.nombre,
            self.cliente_nombre(obj),
            obj.telefono,
        )
    estudiante_celda.short_description = 'Estudiante'
    estudiante_celda.admin_order_field = 'nombre'

    def estado_chat_celda(self, obj):
        etiqueta, slug = etiqueta_estado_chat(getattr(obj, 'estado_chat', ''))
        titulo = obj.get_estado_chat_display() if hasattr(obj, 'get_estado_chat_display') else etiqueta
        return format_html(
            '<span class="eki-est-estado eki-est-estado--{}" title="{}">{}</span>',
            slug,
            titulo,
            etiqueta,
        )
    estado_chat_celda.short_description = 'Estado chat'
    estado_chat_celda.admin_order_field = 'estado_chat'

    def _enlace_diploma(self, obj, curso_id):
        if not curso_id:
            return ''
        certs = [
            c for c in obj.certificados.all()
            if c.curso_id == curso_id and c.emitido and not c.anulado
        ]
        if not certs:
            return ''
        cert = max(certs, key=lambda c: (c.fecha_emision or c.creado_en, c.pk))
        url = reverse('admin:learning_certificado_change', args=[cert.pk])
        return format_html(' · <a href="{}">Diploma</a>', url)

    def curso_celda(self, obj):
        elegido, extra = elegir_progreso_lista(
            obj.progresos.all(),
            getattr(self, '_eki_curso_filter', ''),
        )
        if elegido is None or not elegido.curso_id:
            cuerpo = 'Sin curso'
        else:
            cuerpo = format_html(
                '{} · {}',
                elegido.curso.nombre,
                detalle_progreso(elegido),
            )
            if extra:
                cuerpo = format_html(
                    '{} <span class="eki-est-extra">+{}</span>',
                    cuerpo,
                    extra,
                )
            diploma = self._enlace_diploma(obj, elegido.curso_id)
            if diploma:
                cuerpo = format_html('{}{}', cuerpo, diploma)
        if not obj or not obj.pk:
            return cuerpo
        chat = reverse('conversaciones') + f'?estudiante={obj.pk}'
        return format_html(
            '{}<div class="eki-est-meta">{} · <a href="{}">Chat</a></div>',
            cuerpo,
            self.estado_chat_celda(obj),
            chat,
        )
    curso_celda.short_description = 'Curso'







    def grupos_display(self, obj):
        """Muestra los grupos a los que pertenece el estudiante"""
        grupos = obj.grupos.all()
        if not grupos:
            return format_html('<span style="color:#999;">Sin grupos</span>')
        
        badges = []
        for grupo in grupos[:3]:  # Mostrar máximo 3
            badges.append(f'<span style="background:#e8f5e9;color:#2e7d32;padding:3px 8px;border-radius:8px;font-size:10px;margin-right:3px;">{grupo.emoji} {grupo.nombre}</span>')
        
        html = ''.join(badges)
        if grupos.count() > 3:
            html += f' <span style="color:#999;font-size:10px;">+{grupos.count() - 3} más</span>'
        
        return format_html(html)
    grupos_display.short_description = "👥 Grupos"
    
    # Ver conversaciones removido por solicitud del usuario
    












    def total_mensajes(self, obj):
        """Cuenta cuántos mensajes ha enviado el estudiante"""
        count = WhatsappLog.objects.filter(telefono=obj.telefono).count()
        return format_html(
            '<span style="background:#e3f2fd;padding:4px 8px;border-radius:4px;">{} mensajes</span>',
            count
        )
    total_mensajes.short_description = "💬 Total"

    
    









from core.admin.estudiante_plantilla_admin_legacy import PlantillaAdminDuplicado  # noqa: F401
