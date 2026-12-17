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
from core.admin.estudiante_celdas import EstudianteCeldasMixin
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
    EstudianteCeldasMixin,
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



    
    











    
    # Ver conversaciones removido por solicitud del usuario
    













    
    









from core.admin.estudiante_plantilla_admin_legacy import PlantillaAdminDuplicado  # noqa: F401
