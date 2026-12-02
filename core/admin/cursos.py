from core.admin._common import *  # noqa: F401,F403
from core.admin.curso_acciones_activo import CursoAccionesActivoMixin
from core.admin.curso_acciones_publicacion import CursoAccionesPublicacionMixin
from core.admin.curso_acciones_rag import CursoAccionesRagMixin
from core.admin.forms_course_engine import (
    CursoCourseEngineForm,
    autofill_voice_label,
    configure_course_engine_voice_field,
)
from core.curso.orden_bloques import (
    intercambiar_orden,
    preparar_ordenes_temporales,
    renumerar_orden_1_based,
)
from unfold.decorators import action
from unfold.widgets import UnfoldAdminFileFieldWidget

# ==========================================
# SISTEMA EDUCATIVO - ADMINISTRACIÓN
# ==========================================

# Alta de módulo: 1 sección + N microcontenidos vacíos (inactivos hasta completar).
MODULO_ALTA_PASOS_PLANTILLA = 3


def _botones_mover_bloque(obj, kind: str):
    """Enlaces ↑↓ nativos (Unfold): solo si el registro ya tiene PK."""
    if not obj or not obj.pk or not getattr(obj, 'modulo_id', None):
        return format_html(
            '<span style="color:#94a3b8;font-size:12px;">Guarde para reordenar</span>'
        )
    up = reverse(
        'admin:core_modulo_mover_bloque',
        args=[obj.modulo_id, kind, obj.pk, 'up'],
    )
    down = reverse(
        'admin:core_modulo_mover_bloque',
        args=[obj.modulo_id, kind, obj.pk, 'down'],
    )
    return format_html(
        '<span class="eki-orden-btns" style="display:inline-flex;gap:4px;align-items:center;">'
        '<a class="button" href="{}" title="Subir" style="padding:2px 8px;min-width:2rem;text-align:center;">↑</a>'
        '<a class="button" href="{}" title="Bajar" style="padding:2px 8px;min-width:2rem;text-align:center;">↓</a>'
        '<span style="color:#6b6575;font-size:12px;margin-left:4px;">#{}</span>'
        '</span>',
        up,
        down,
        obj.orden,
    )


def sembrar_plantilla_modulo(modulo, *, n_pasos: int = MODULO_ALTA_PASOS_PLANTILLA) -> dict:
    """
    Tras el alta: garantiza 1 sección y N microcontenidos vacíos (activo=False).
    No pisa secciones/pasos que el operador ya haya cargado en el mismo POST.
    Cursos modo clases: 1 solo paso, sin exigir *listo*.
    """
    created = {'seccion': False, 'pasos': 0}
    if not modulo or not modulo.pk:
        return created

    curso = getattr(modulo, 'curso', None)
    modo_clases = bool(curso and getattr(curso, 'es_modo_clases', lambda: False)())
    if modo_clases:
        n_pasos = 1

    seccion = modulo.secciones.order_by('orden', 'id').first()
    if seccion is None:
        if modo_clases:
            titulo_sec = (modulo.titulo or '').strip() or 'Clase'
        else:
            titulo_sec = 'Bloque 1'
        seccion = SeccionModulo.objects.create(
            modulo=modulo,
            orden=1,
            titulo=titulo_sec[:200],
            activa=True,
        )
        created['seccion'] = True

    if modulo.pasos.exists():
        return created

    for i in range(1, max(1, int(n_pasos)) + 1):
        PasoModulo.objects.create(
            modulo=modulo,
            seccion=seccion,
            orden=i,
            titulo=('Bienvenida' if modo_clases and i == 1 else f'Microcontenido {i}'),
            contenido='',
            activo=False,
            requiere_listo_para_avanzar=not modo_clases,
        )
        created['pasos'] += 1
    return created


def asegurar_seccion_y_primer_paso(modulo) -> tuple:
    """Garantiza 1 sección + 1er paso (no borra pasos extra)."""
    seccion = modulo.secciones.order_by('orden', 'id').first()
    if seccion is None:
        titulo_sec = (modulo.titulo or '').strip() or f'Clase {modulo.numero}'
        seccion = SeccionModulo.objects.create(
            modulo=modulo,
            orden=1,
            titulo=titulo_sec[:200],
            activa=True,
        )
    elif not (seccion.titulo or '').strip():
        seccion.titulo = ((modulo.titulo or '').strip() or f'Clase {modulo.numero}')[:200]
        seccion.save(update_fields=['titulo'])

    paso = modulo.pasos.order_by('orden', 'id').first()
    curso = getattr(modulo, 'curso', None)
    modo_clases = bool(curso and getattr(curso, 'es_modo_clases', lambda: False)())
    if paso is None:
        paso = PasoModulo.objects.create(
            modulo=modulo,
            seccion=seccion,
            orden=1,
            titulo='Bienvenida',
            contenido='',
            activo=False,
            requiere_listo_para_avanzar=not modo_clases,
        )
    elif paso.seccion_id != seccion.id:
        paso.seccion = seccion
        paso.save(update_fields=['seccion'])
    return seccion, paso


def aplicar_clase_simple_desde_form(form, formsets=None) -> PasoModulo | None:
    """
    Sincroniza pestaña Clase → 1er PasoModulo (texto / media / activo).
    Solo campos Clase realmente editados. Si Materiales guardó el 1er paso
    en el mismo POST, no pisar su contenido (bug Agrosavia / varios micros).
    """
    modulo = form.instance
    if not modulo or not modulo.pk:
        return None
    if not _form_toco_clase_simple(form):
        return None
    cd = getattr(form, 'cleaned_data', None) or {}
    changed = getattr(form, 'changed_data', None)
    strict = changed is not None
    seccion, paso = asegurar_seccion_y_primer_paso(modulo)

    inline_guardo_contenido = _formsets_guardaron_contenido_paso(formsets, paso)

    update_fields = []
    texto = (cd.get('clase_texto') or '').strip()
    tocar_texto = (
        (strict and 'clase_texto' in changed)
        or (not strict and bool(texto))
    )
    if tocar_texto and not inline_guardo_contenido:
        if texto != (paso.contenido or ''):
            paso.contenido = texto
            update_fields.append('contenido')

    titulo_paso = (cd.get('titulo') or modulo.titulo or '').strip() or 'Bienvenida'
    if not (paso.titulo or '').strip() or paso.titulo.startswith('Microcontenido'):
        paso.titulo = titulo_paso[:200]
        update_fields.append('titulo')

    pending = getattr(form, '_clase_pending_media_url', None)
    url_manual = (cd.get('clase_url') or '').strip()
    url_field_changed = changed is not None and 'clase_url' in changed
    async_res = getattr(form, '_clase_pending_media_async', None)
    tocar_url = (
        bool(pending)
        or bool(async_res)
        or url_field_changed
        or getattr(form, '_clase_reset_media_wa', False)
        or (not strict and bool(url_manual))
    )
    if async_res and not pending:
        pending = async_res.get('url')
    new_url = (pending or url_manual or '').strip()
    if tocar_url and new_url and new_url != (paso.media_url or ''):
        paso.media_url = new_url
        update_fields.append('media_url')
        if async_res is not None:
            paso.media_wa_apto = None
            update_fields.append('media_wa_apto')
        elif getattr(form, '_clase_pending_media_wa_apto', None) is not None:
            paso.media_wa_apto = bool(form._clase_pending_media_wa_apto)
            update_fields.append('media_wa_apto')
    elif tocar_url and not new_url and (paso.media_url or '').strip():
        paso.media_url = ''
        paso.media_wa_apto = None
        update_fields.extend(['media_url', 'media_wa_apto'])
        if paso.pk:
            from core.curso.media_encode_async import limpiar_estado_encode_paso

            limpiar_estado_encode_paso(paso.pk)

    tocar_activo = (
        (strict and 'clase_activo' in changed)
        or (not strict and 'clase_activo' in cd)
    )
    subio_media = bool(tocar_url and new_url)
    quito_media = bool(tocar_url and not new_url)
    if subio_media and not paso.activo:
        paso.activo = True
        update_fields.append('activo')
    elif tocar_activo:
        activo = bool(cd.get('clase_activo'))
        if (
            not activo
            and (paso.media_url or '').strip()
            and not quito_media
        ):
            activo = True
        if activo != bool(paso.activo):
            paso.activo = activo
            update_fields.append('activo')

    if seccion.titulo != ((modulo.titulo or '').strip() or seccion.titulo):
        seccion.titulo = ((modulo.titulo or '').strip() or seccion.titulo)[:200]
        seccion.save(update_fields=['titulo'])

    if update_fields:
        paso.save(update_fields=list(dict.fromkeys(update_fields)))
    return paso if update_fields else None


def _formsets_guardaron_contenido_paso(formsets, paso) -> bool:
    """True si el inline Materiales envió contenido para el mismo paso en este POST."""
    if not formsets or not paso:
        return False
    for fs in formsets:
        if getattr(fs, 'model', None) is not PasoModulo:
            continue
        for f in fs.forms:
            cleaned = getattr(f, 'cleaned_data', None) or {}
            if cleaned.get('DELETE'):
                continue
            inst = getattr(f, 'instance', None)
            if inst is None:
                continue
            same_pk = getattr(inst, 'pk', None) and inst.pk == paso.pk
            if not same_pk:
                continue
            changed = getattr(f, 'changed_data', None)
            if changed is not None and 'contenido' in changed:
                return True
            if (cleaned.get('contenido') or '').strip() and f.has_changed():
                return True
    return False


def _form_toco_clase_simple(form) -> bool:
    """True si el POST/form tocó Clase (evita overwrite Materiales en Guardar genérico)."""
    if getattr(form, '_clase_pending_media_url', None):
        return True
    if getattr(form, '_clase_pending_media_async', None):
        return True
    cd = getattr(form, 'cleaned_data', None) or {}
    if cd.get('clase_archivo') or (cd.get('clase_url') or '').strip():
        return True
    changed = getattr(form, 'changed_data', None)
    if changed is not None:
        return any(
            name in changed
            for name in ('clase_texto', 'clase_archivo', 'clase_url', 'clase_activo')
        )
    if (cd.get('clase_texto') or '').strip():
        return True
    if cd.get('clase_activo') is True:
        return True
    return False




class ModuloInline(admin.TabularInline):
    """Módulos dentro del curso"""
    model = Modulo
    extra = 1
    fields = ('numero', 'titulo', 'descripcion', 'duracion_dias')
    ordering = ['numero']


class DocumentoRAGInline(admin.StackedInline):
    """Documentos RAG para la base de conocimiento IA del curso"""
    model = DocumentoRAG
    extra = 0
    verbose_name = '📄 Documento RAG'
    verbose_name_plural = 'DOCUMENTOS RAG — Base de Conocimiento para Agentes IA'
    readonly_fields = ('estado_badge', 'chunks_indexados', 'fecha_subida', 'fecha_indexado')
    fields = ('nombre', 'archivo', 'tipo', 'uso_agente', 'descripcion', 'estado_badge', 'chunks_indexados', 'fecha_subida', 'fecha_indexado')

    def estado_badge(self, obj):
        if not obj.pk:
            return '-'
        colors = {'pendiente': '#ffc107', 'indexado': '#28a745', 'error': '#dc3545'}
        color = colors.get(obj.estado, '#6c757d')
        return format_html(
            '<span style="background:{};color:white;padding:3px 10px;border-radius:12px;font-size:11px;">{}</span>',
            color, obj.get_estado_display()
        )
    estado_badge.short_description = 'Estado RAG'


class PreguntaAbiertaFinalInline(admin.TabularInline):
    """Preguntas abiertas finales dentro del curso (máximo 3)."""
    model = PreguntaAbiertaFinalCurso
    extra = 1
    max_num = 3
    fields = ('orden', 'pregunta', 'activa')
    ordering = ('orden', 'id')
    verbose_name = '📝 Pregunta Abierta Final'
    verbose_name_plural = 'PREGUNTAS ABIERTAS FINALES (MAX 3)'


class TipoOrganizacionCursoFilter(admin.SimpleListFilter):
    """Con organización / catálogo general. No decide campañas."""
    title = 'Tipo'
    parameter_name = 'eki_tipo'

    def lookups(self, request, model_admin):
        return (
            ('con_org', 'Con organización'),
            ('general', 'Catálogo general'),
        )

    def queryset(self, request, queryset):
        if self.value() == 'con_org':
            return queryset.filter(cliente__isnull=False)
        if self.value() == 'general':
            return queryset.filter(cliente__isnull=True)
        return queryset


@admin.register(Curso)
class CursoAdmin(
    CursoAccionesActivoMixin,
    CursoAccionesPublicacionMixin,
    CursoAccionesRagMixin,
    admin.ModelAdmin,
):
    """Administración de cursos"""
    form = CursoCourseEngineForm
    change_form_template = 'admin/core/curso/change_form.html'
    # Listado limpio P1: ≤6 columnas (RAG/GEI/IA/orden → ficha o acciones).
    list_display = (
        'logo_org',
        'nombre',
        'cliente_nombre',
        'experiencia_display',
        'total_modulos_display',
        'activo',
    )
    list_filter = (
        'cliente', TipoOrganizacionCursoFilter, 'activo', 'catalogo_menu',
        'modo_aula', 'visible_en_aula',
        CursoListoCampanaFilter,
    )
    autocomplete_fields = ('cliente',)
    search_fields = ('nombre', 'descripcion', 'cliente__nombre')
    list_editable = ()
    inlines = [ModuloInline, DocumentoRAGInline, PreguntaAbiertaFinalInline]
    readonly_fields = (
        'course_engine_voz_preview',
        'tope_whatsapp_resumen',
        'version_en_curso_resumen',
        'constructor_oficial_enlace',
    )
    actions = [
        'ver_todos_modulos', 'añadir_clase_rapida',
        'indexar_documentos_rag', 'indexar_contenido_modulos',
        'activar_cursos', 'desactivar_cursos', 'copiar_a_otro_cliente', 'copiar_a_analytics_pruebas',
        'publicar_modulos_seleccionados',
        'publicar_version_accion',
        'migrar_cohorte_accion',
    ]
    # change_list_template = 'admin/curso_changelist.html'  # Eliminado para usar el template estándar de Django
    
    fieldsets = (
        ('Datos del curso', {
            'fields': (
                'nombre', 'descripcion', 'cliente', 'duracion_semanas',
                'activo', 'catalogo_menu', 'visible_en_studio', 'visible_en_aula', 'modo_aula', 'orden',
                'tope_whatsapp_resumen',
            ),
            'description': mark_safe(
                '<p><strong>Cómo elegir el proceso del curso</strong> '
                '(campo <em>Experiencia en aula</em> — también se ve en el listado)</p>'
                '<ul style="margin:0.4rem 0 0;padding-left:1.2rem;">'
                '<li><strong>Módulos (WhatsApp + avance)</strong> — flujo clásico con *listo*, '
                'puntos/ranking si la org los tiene activos.</li>'
                '<li><strong>Clases / biblioteca</strong> — informativo en Aprende: '
                'Biblioteca = «mis clases», <em>sin gamificación ni *listo* por WA</em> '
                '(se apagan solos al guardar). Use un nombre claro para la lista Excel '
                '(ej. «Cenipalma - Clases Aprende», guión simple).</li>'
                '</ul>'
            ),
        }),
        ('Versión en curso', {
            'fields': ('version_en_curso_resumen',),
            'description': mark_safe(
                '<p>Congelar el ensamblado actual: acción '
                '<em>Publicar versión del curso</em> (pide confirmación; no mueve cohorte).</p>'
                '<p>La cohorte viva queda fijada a la versión de su inscripción. '
                'Para anclar a la publicada use '
                '<em>Migrar cohorte a la versión publicada</em>.</p>'
                '<p>Con <code>EKI_CURSO_VERSIONES</code> apagado no escribe ni cambia la entrega.</p>'
            ),
        }),
        ('Constructor oficial', {
            'fields': ('constructor_oficial_enlace',),
            'description': mark_safe(
                '<p>Bloque 5: módulos, bloques y mensajes de texto. '
                'Guardar no publica. Requiere <code>EKI_CONSTRUCTOR_CURSOS</code>.</p>'
            ),
        }),
        ('Ritmo drip y acceso', {
            'classes': ('collapse',),
            'fields': (
                'dias_espera_entre_modulos',
                'usar_gamificacion',
                'habilitar_pregunta_abierta_final',
            ),
            'description': mark_safe(
                '<p><strong>0</strong> = avance inmediato con <em>listo</em>. '
                '<strong>&gt; 0</strong> = días de espera entre módulos.</p>'
                '<p>Override por cliente: tabla <em>Ritmo drip por curso</em> en la ficha Cliente.</p>'
            ),
        }),
        ('IA y retos', {
            'classes': ('collapse',),
            'fields': (
                'usar_agentes_ia',
                'perfil_facilitador',
                'contexto_participantes',
                'nombre_agente_tutor',
                'nombre_agente_asistente',
                'preguntas_ejemplo_ia',
            ),
            'description': mark_safe(
                '<p><strong>Facilitador:</strong> hereda del Cliente o fuerce Claudia / tecnicoagro '
                '(copiloto AGROSAVIA). Claudia no se elimina.</p>'
                '<p><strong>Retos:</strong> la guía del curso orienta tono. En cada '
                '<em>módulo checkpoint</em> puede fijar <em>Tipo de reto</em> + <em>Guía del reto</em>.</p>'
                '<p><strong>Tope WhatsApp:</strong> ver resumen arriba; en cada módulo '
                'use «Activo en WhatsApp» para pausar sin borrar.</p>'
            ),
        }),
        ('GEI y WhatsApp', {
            'classes': ('collapse',),
            'fields': ('tiene_formulario_gei', 'enlace_grupo_whatsapp'),
            'description': mark_safe(
                '<p>Recolección GEI al completar el módulo disparador (Formulario → Tipos de formulario). '
                '<a href="/admin/gei/panel/" target="_blank">Panel GEI</a></p>'
            ),
        }),
        ('Course Engine (video IA)', {
            'classes': ('collapse',),
            'fields': (
                'course_engine_format',
                'course_engine_podcast_minutos',
                'course_engine_tier',
                'course_engine_voice_id',
                'course_engine_voice_label',
                'course_engine_voz_preview',
            ),
            'description': mark_safe(
                '<p><strong>Formato</strong> = cómo se segmenta cada módulo (pasos WA): '
                'solo video, video+infografía, o mixto con podcast.</p>'
                '<p><strong>Tier</strong> = calidad/costo del MP4 (Runway en estándar/premium). '
                '<strong>Podcast (min)</strong> aplica solo en <em>Mixto completo</em>.</p>'
                '<ul style="margin:0.4rem 0 0;padding-left:1.2rem;">'
                '<li>CLI bundle: <code>course_engine_generate_bundle --modulo-id N</code></li>'
                '<li><strong>Voice ID</strong> = ElevenLabs (biblioteca o clon cliente).</li>'
                '<li>Studio (subir RAG + generar video): botón <strong>Course Engine</strong> arriba en la ficha del curso.</li>'
                '</ul>'
            ),
        }),
    )
    
    def cliente_nombre(self, obj):
        """Muestra si es curso específico de un cliente"""
        if obj.cliente:
            return obj.cliente.nombre
        return format_html('<span style="color:#999;font-style:italic;">General (eki)</span>')
    cliente_nombre.short_description = "Organización"

    def tope_whatsapp_resumen(self, obj):
        from core.curso.modulo_publicacion import resumen_tope_avance_wa

        if not obj or not obj.pk:
            return 'Guarde el curso y cree módulos para ver el tope WA.'
        info = resumen_tope_avance_wa(obj)
        return format_html(
            '<div style="padding:10px 12px;background:#f5f5f5;border-radius:8px;'
            'border-left:4px solid #9A6CAC;max-width:40rem;">{}</div>',
            info.get('texto_admin') or '',
        )
    tope_whatsapp_resumen.short_description = 'Hasta dónde llega WhatsApp'

    def logo_org(self, obj):
        from core.admin.clientes import ClienteAdmin

        cli = getattr(obj, 'cliente', None)
        if not cli:
            return '—'
        return ClienteAdmin.logo_thumb(self, cli)
    logo_org.short_description = ''

    def add_view(self, request, form_url='', extra_context=None):
        return redirect('admin_curso_nuevo')

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                '<int:curso_id>/preview-voz/',
                self.admin_site.admin_view(self.preview_voz_curso_view),
                name='core_curso_preview_voz',
            ),
            path(
                '<int:curso_id>/publicar-modulos/',
                self.admin_site.admin_view(self.publicar_modulos_curso_view),
                name='core_curso_publicar_modulos',
            ),
            path(
                '<int:curso_id>/constructor/',
                self.admin_site.admin_view(self.constructor_curso_view),
                name='core_curso_constructor',
            ),
        ]
        return custom + urls

    def preview_voz_curso_view(self, request, curso_id):
        from core.admin.course_engine_voice import preview_voz_curso_view
        return preview_voz_curso_view(request, curso_id)

    def course_engine_voz_preview(self, obj):
        from django.urls import reverse

        from core.admin.course_engine_voice import html_boton_preview_voz
        from core.course_engine.voice_config import resolver_voice_id_curso, resolver_voice_label_curso

        if not obj or not obj.pk:
            return mark_safe('<p style="color:#666;margin:0;">Guarde el curso para probar la voz.</p>')
        url = reverse('admin:core_curso_preview_voz', args=[obj.pk])
        vid = resolver_voice_id_curso(obj)
        label = resolver_voice_label_curso(obj) or 'Voz del curso'
        return html_boton_preview_voz(
            preview_url=url, voice_id=vid, label=label,
            curso_or_modulo_id=obj.pk, es_modulo=False,
        )
    course_engine_voz_preview.short_description = 'Prueba QA'

    def constructor_curso_view(self, request, curso_id):
        from core.cursos.constructor.vistas import constructor_curso_view

        return constructor_curso_view(self, request, curso_id)

    def change_view(self, request, object_id, form_url='', extra_context=None):
        extra_context = extra_context or {}
        obj = self.get_object(request, object_id)
        if obj:
            from django.db.models import Count
            from django.urls import reverse

            from core.models import Campana, Curso, Estudiante, ProgresoEstudiante
            from core.curso.module_builder import module_builder_habilitado_para_curso
            from core.puentes import contexto_identidad_org

            extra_context.update(contexto_identidad_org(getattr(obj, 'cliente', None)))
            extra_context['eki_curso_experiencia'] = obj.get_modo_aula_display()
            inscritos = ProgresoEstudiante.objects.filter(curso=obj).count()
            completados = ProgresoEstudiante.objects.filter(
                curso=obj,
                completado=True,
            ).count()
            from core.curso.modulo_publicacion import resumen_publicacion_curso, total_modulos_publicados_wa

            extra_context['eki_curso_stats'] = {
                'modulos': obj.modulos.count(),
                'modulos_publicados': (
                    total_modulos_publicados_wa(obj)
                    if not obj.es_modo_clases()
                    else obj.modulos.count()
                ),
                'inscritos': inscritos,
                'completados': completados,
                'pct_completados': (
                    int(round(completados / inscritos * 100))
                    if inscritos
                    else 0
                ),
            }
            extra_context['eki_modulos_publicacion'] = resumen_publicacion_curso(obj)
            ultima = (
                Campana.objects.filter(curso_destino=obj)
                .order_by('-fecha_creacion')
                .first()
            )
            extra_context['eki_curso_ultima_campana'] = ultima
            extra_context['eki_curso_modulos_url'] = (
                reverse('admin:core_modulo_changelist')
                + f'?curso__id__exact={obj.pk}'
            )
            from core.cursos.constructor.camino import contexto_camino_autoria

            camino = contexto_camino_autoria(obj, request)
            extra_context['eki_curso_constructor_url'] = camino['constructor_url']
            extra_context['eki_camino_duplicado'] = camino['camino_duplicado']
            extra_context['eki_builder_legado_activo'] = camino['builder_legado_activo']
            first_mod = obj.modulos.order_by('numero').first()
            extra_context['eki_curso_builder_url'] = None
            if first_mod and camino['builder_legado_activo']:
                extra_context['eki_curso_builder_url'] = reverse(
                    'admin_module_builder',
                    args=[first_mod.pk],
                )
            extra_context['eki_curso_ce_studio_url'] = reverse(
                'admin_course_engine_studio',
                args=[obj.pk],
            )
            extra_context['eki_curso_publicar_modulos_url'] = reverse(
                'admin:core_curso_publicar_modulos',
                args=[obj.pk],
            )
            extra_context['eki_curso_wizard_url'] = reverse('admin_curso_nuevo')
        return super().change_view(request, object_id, form_url, extra_context=extra_context)

    def get_form(self, request, obj=None, change=False, **kwargs):
        # Formulario custom con campos extra; no restringir por fieldsets planos.
        kwargs.pop('fields', None)
        kwargs.pop('exclude', None)
        return CursoCourseEngineForm

    @admin.display(description='Experiencia', ordering='modo_aula')
    def experiencia_display(self, obj):
        if obj.es_modo_clases():
            return format_html(
                '<span style="background:#efe8f5;color:#5F3A6E;padding:3px 8px;'
                'border-radius:6px;font-size:11px;font-weight:700;">Clases · Aprende</span>'
            )
        return format_html(
            '<span style="background:#e8f0fe;color:#1a56a0;padding:3px 8px;'
            'border-radius:6px;font-size:11px;font-weight:700;">Módulos · WhatsApp</span>'
        )
    
    def total_modulos_display(self, obj):
        count = obj.modulos.count()
        return format_html(
            '<span style="font-variant-numeric:tabular-nums;">{}</span>',
            count
        )
    total_modulos_display.short_description = "Módulos"
    
    def ver_modulos_link(self, obj):
        """Link para ver todos los módulos del curso"""
        url = f"/admin/core/modulo/?curso__id__exact={obj.id}"
        count = obj.modulos.count()
        
        # Contar archivos multimedia totales
        from django.db.models import Count
        total_archivos = ArchivoModulo.objects.filter(modulo__curso=obj, activo=True).count()
        
        html = f'<a href="{url}" style="color:#2196F3;">📋 {count} módulo(s)</a>'
        if total_archivos > 0:
            html += f' <span style="color:#999;font-size:11px;">• {total_archivos} archivos</span>'
        return format_html(html)
    ver_modulos_link.short_description = "Gestión"

    def docs_rag_count(self, obj):
        """Muestra cantidad de documentos RAG indexados"""
        total = obj.documentos_rag.count()
        indexados = obj.documentos_rag.filter(estado='indexado').count()
        if total == 0:
            return format_html('<span style="color:#999;font-size:11px;">Sin docs</span>')
        color = '#28a745' if indexados == total else '#ffc107'
        return format_html(
            '<span style="background:{};color:white;padding:3px 8px;border-radius:4px;font-size:11px;">'
            '📚 {}/{}</span>',
            color, indexados, total
        )
    docs_rag_count.short_description = "RAG"

    def save_formset(self, request, form, formset, change):
        """Al guardar DocumentoRAG inline, encolar indexación (no bloquear request)."""
        from core.admin.commercial import _encolar_o_indexar_rag_doc

        instances = formset.save(commit=False)
        for instance in instances:
            if isinstance(instance, DocumentoRAG):
                if not instance.subido_por_id:
                    instance.subido_por = request.user
                instance.save()
                if instance.estado == 'pendiente' and instance.archivo:
                    _encolar_o_indexar_rag_doc(
                        request, self, 'DocumentoRAG', instance, show_index_message=False,
                    )
            else:
                instance.save()
        formset.save_m2m()
        # Manejar eliminaciones
        for obj in formset.deleted_objects:
            if isinstance(obj, DocumentoRAG):
                from core.agentes.rag_manager import rag_manager
                rag_manager.eliminar_documento(obj.cliente_id, obj.curso_id, obj.nombre)
            obj.delete()

    @admin.display(description='Constructor')
    def constructor_oficial_enlace(self, obj):
        from django.urls import reverse

        from core.cursos.constructor.servicio import constructor_activo

        if not obj or not obj.pk:
            return 'Guarde el curso para abrir el constructor.'
        if not constructor_activo():
            return mark_safe(
                '<span style="color:#6b6575;">Flag '
                '<code>EKI_CONSTRUCTOR_CURSOS</code> apagado.</span>'
            )
        url = reverse('admin:core_curso_constructor', args=[obj.pk])
        return format_html(
            '<p style="margin:0 0 0.35rem;"><a class="button default" href="{}" '
            'style="font-weight:700;">Constructor oficial (recomendado)</a></p>'
            '<p style="margin:0;color:#6b6575;font-size:0.88rem;">'
            'Camino Bloque 5: módulos, bloques y mensajes.</p>',
            url,
        )

    @admin.display(description='Versión publicada y cohorte')
    def version_en_curso_resumen(self, obj):
        from core.cursos.autoria.servicio import (
            conteo_progresos_por_version,
            versiones_activas,
        )

        if not obj or not obj.pk:
            return '—'
        flag = 'prendido' if versiones_activas() else 'apagado'
        vp = obj.version_publicada
        if vp is None:
            return f'Sin versión publicada (flag {flag}).'
        from core.models import CursoVersion

        filas = conteo_progresos_por_version(obj)
        numeros = {
            v.id: v.numero
            for v in CursoVersion.objects.filter(curso=obj).only('id', 'numero')
        }
        partes = []
        for fila in filas:
            vid = fila['curso_version_id']
            if vid is None:
                etiqueta = 'sin versión'
            elif vid == vp.id:
                etiqueta = f'v{vp.numero} (publicada)'
            else:
                etiqueta = f'v{numeros.get(vid, vid)}'
            partes.append(f'{etiqueta}: {fila["n"]}')
        detalle = '; '.join(partes) if partes else 'nadie activo'
        return f'Publicada v{vp.numero}. Activos → {detalle}. Flag {flag}.'




class PreguntaExamenInline(admin.TabularInline):
    """Preguntas dentro del examen"""
    model = PreguntaExamen
    extra = 1
    fields = ('numero', 'pregunta', 'respuesta_correcta', 'puntos')
    ordering = ['numero']


class ExamenAdmin(admin.ModelAdmin):
    """Administración de exámenes"""
    list_display = ('curso_nombre', 'total_preguntas_display', 'puntaje_minimo')
    list_filter = ('curso',)
    search_fields = ('curso__nombre', 'instrucciones')
    inlines = [PreguntaExamenInline]
    
    fieldsets = (
        ('📝 Configuración del Examen', {
            'fields': ('curso', 'instrucciones', 'puntaje_minimo')
        }),
    )
    
    def curso_nombre(self, obj):
        return f"{obj.curso.emoji} {obj.curso.nombre}"
    curso_nombre.short_description = "Curso"
    
    def total_preguntas_display(self, obj):
        count = obj.preguntas.count()
        return format_html(
            '<span style="background:#fff3cd;padding:4px 8px;border-radius:4px;">{} preguntas</span>',
            count
        )
    total_preguntas_display.short_description = "Preguntas"


class PreguntaExamenAdmin(admin.ModelAdmin):
    """Administración de preguntas de examen"""
    list_display = ('numero_pregunta', 'examen', 'puntos', 'pregunta_preview')
    list_filter = ('examen__curso',)
    search_fields = ('pregunta', 'respuesta_correcta')
    ordering = ['examen', 'numero']
    
    fieldsets = (
        ('❓ Pregunta', {
            'fields': ('examen', 'numero', 'pregunta')
        }),
        ('✅ Respuesta', {
            'fields': ('respuesta_correcta', 'puntos'),
            'description': 'Palabras clave separadas por comas (la IA evaluará si están presentes)'
        }),
    )
    
    def numero_pregunta(self, obj):
        return f"Pregunta {obj.numero}"
    numero_pregunta.short_description = "N°"
    
    def pregunta_preview(self, obj):
        preview = obj.pregunta[:80] + "..." if len(obj.pregunta) > 80 else obj.pregunta
        return preview
    pregunta_preview.short_description = "Pregunta"


@admin.register(ProgresoEstudiante)
class ProgresoEstudianteAdmin(admin.ModelAdmin):
    """Seguimiento del progreso de estudiantes"""
    list_display = (
        'estudiante', 'curso', 'barra_progreso', 'modulo_actual',
        'completado_badge', 'fecha_ultimo_avance',
    )
    list_filter = ('completado', 'curso', 'fecha_inicio')
    search_fields = ('estudiante__nombre', 'estudiante__telefono', 'curso__nombre')
    readonly_fields = ('fecha_inicio', 'porcentaje_avance', 'info_certificado')
    list_per_page = 50
    ordering = ('-fecha_inicio',)
    actions = ['exportar_progreso_excel', 'exportar_progreso_csv', 'generar_certificados_pendientes']  # ✅ Nuevas acciones
    
    fieldsets = (
        ('👤 Estudiante y Curso', {
            'fields': ('estudiante', 'curso')
        }),
        ('📊 Progreso', {
            'fields': ('modulo_actual', 'completado', 'porcentaje_avance')
        }),
        ('📅 Fechas', {
            'fields': ('fecha_inicio', 'fecha_ultimo_avance', 'fecha_completado')
        }),
    )
    
    def barra_progreso(self, obj):
        """Muestra una barra de progreso visual"""
        porcentaje = obj.porcentaje_avance()
        
        # Colores según progreso
        if porcentaje >= 80:
            color = '#4caf50'
        elif porcentaje >= 50:
            color = '#ff9800'
        else:
            color = '#f44336'
        
        return format_html(
            '<div style="width:100px;height:20px;background:#f0f0f0;border-radius:10px;overflow:hidden;border:1px solid #ddd;">'
            '<div style="width:{}%;height:100%;background:{};transition:width 0.3s;display:flex;align-items:center;justify-content:center;color:white;font-size:11px;font-weight:bold;">'
            '{}%'
            '</div></div>',
            porcentaje, color, porcentaje
        )
    barra_progreso.short_description = "Progreso"
    
    def certificado_status(self, obj):
        """Muestra si hay certificado generado"""
        if obj.completado:
            certificado = Certificado.objects.filter(estudiante=obj.estudiante, curso=obj.curso, emitido=True).first()
            if certificado:
                return format_html(
                    '<span style="color:#4caf50;font-weight:bold;">🏆 Emitido</span>'
                )
            else:
                return format_html(
                    '<span style="color:#ff9800;font-weight:bold;">⏳ Pendiente</span>'
                )
        return format_html('<span style="color:#999;">-</span>')
    certificado_status.short_description = "Certificado"
    
    def info_certificado(self, obj):
        """Información del certificado en los detalles"""
        if obj.completado:
            certificado = Certificado.objects.filter(estudiante=obj.estudiante, curso=obj.curso).first()
            if certificado:
                return format_html(
                    '<div style="background:#f5f5f5;padding:10px;border-radius:4px;border-left:4px solid #4caf50;">'
                    '<strong>✅ Certificado Generado</strong><br>'
                    'Código: <code>{}</code><br>'
                    'Calificación: <strong>{}</strong>%<br>'
                    'Emitido: {}'
                    '</div>',
                    certificado.codigo_verificacion,
                    int(certificado.calificacion_final),
                    certificado.fecha_emision.strftime('%d/%m/%Y') if certificado.fecha_emision else 'N/A'
                )
            else:
                return format_html(
                    '<div style="background:#fff3cd;padding:10px;border-radius:4px;border-left:4px solid #ff9800;">'
                    '<strong>⏳ Certificado Pendiente</strong><br>'
                    'El curso está completo pero el certificado aún no se ha generado'
                    '</div>'
                )
        return format_html(
            '<div style="background:#f5f5f5;padding:10px;border-radius:4px;border-left:4px solid #999;">'
            '<span style="color:#999;">El curso aún no está completo</span>'
            '</div>'
        )
    info_certificado.short_description = "Estado del Certificado"
    
    def porcentaje_badge(self, obj):
        porcentaje = obj.porcentaje_avance()
        if porcentaje >= 80:
            color = '#4caf50'
        elif porcentaje >= 50:
            color = '#ff9800'
        else:
            color = '#f44336'
        return format_html(
            '<span style="background:{};color:white;padding:4px 12px;border-radius:12px;font-weight:bold;"{}%</span>',
            color, porcentaje
        )
    porcentaje_badge.short_description = "Avance"
    
    def completado_badge(self, obj):
        if obj.completado:
            return format_html('<span style="color:green;">✅ Completo</span>')
        return format_html('<span style="color:orange;">⏳ En progreso</span>')
    completado_badge.short_description = "Estado"
    
    @admin.action(description='🏆 Generar certificados pendientes')
    def generar_certificados_pendientes(self, request, queryset):
        """Genera certificados para cursos completados que no los tienen"""
        from core.certificados.certificado_service import generar_y_guardar_certificado, crear_certificado_automatico, enviar_certificado_whatsapp
        
        generados = 0
        errores = 0
        
        for progreso in queryset.filter(completado=True):
            certificado = Certificado.objects.filter(estudiante=progreso.estudiante, curso=progreso.curso).first()
            if not certificado:
                try:
                    certificado = crear_certificado_automatico(
                        progreso.estudiante, progreso.curso, encolar=False,
                    )
                    if certificado and not certificado.emitido:
                        generar_y_guardar_certificado(certificado)
                    if certificado and certificado.emitido:
                        enviar_certificado_whatsapp(certificado)
                    generados += 1
                except Exception as e:
                    logger.error(f"Error al generar certificado para {progreso.estudiante.nombre}: {str(e)}")
                    errores += 1
        
        if generados > 0:
            self.message_user(request, f'✅ {generados} certificado(s) generado(s) y enviado(s)', messages.SUCCESS)
        if errores > 0:
            self.message_user(request, f'❌ {errores} error(es) al generar', messages.ERROR)
    
    @admin.action(description='📊 Exportar progreso a Excel')
    def exportar_progreso_excel(self, request, queryset):
        """Exporta el progreso de estudiantes a Excel"""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from datetime import datetime
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Progreso Estudiantes"
        
        # Encabezados
        headers = ['Estudiante', 'Teléfono', 'Curso', 'Módulo Actual', 'Avance %', 'Completado', 'Fecha Inicio', 'Fecha Completado']
        ws.append(headers)
        
        # Estilo
        header_fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
        
        # Datos
        for progreso in queryset:
            ws.append([
                progreso.estudiante.nombre,
                f"+{progreso.estudiante.telefono}",
                progreso.curso.nombre,
                progreso.modulo_actual or 'No iniciado',
                progreso.porcentaje_avance(),
                "Sí" if progreso.completado else "No",
                progreso.fecha_inicio.strftime('%Y-%m-%d %H:%M'),
                progreso.fecha_completado.strftime('%Y-%m-%d %H:%M') if progreso.fecha_completado else 'N/A'
            ])
        
        # Ajustar anchos
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 18
        ws.column_dimensions['C'].width = 30
        ws.column_dimensions['D'].width = 15
        ws.column_dimensions['E'].width = 10
        ws.column_dimensions['F'].width = 12
        ws.column_dimensions['G'].width = 20
        ws.column_dimensions['H'].width = 20
        
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        filename = f'progreso_estudiantes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        wb.save(response)
        return response
    
    @admin.action(description='📄 Exportar progreso a CSV')
    def exportar_progreso_csv(self, request, queryset):
        """Exporta el progreso de estudiantes a CSV"""
        import csv
        from datetime import datetime
        
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        filename = f'progreso_estudiantes_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        writer = csv.writer(response)
        writer.writerow(['Estudiante', 'Teléfono', 'Curso', 'Módulo Actual', 'Avance %', 'Completado', 'Fecha Inicio', 'Fecha Completado'])
        
        for progreso in queryset:
            writer.writerow([
                progreso.estudiante.nombre,
                f"+{progreso.estudiante.telefono}",
                progreso.curso.nombre,
                progreso.modulo_actual or 'No iniciado',
                progreso.porcentaje_avance(),
                "Sí" if progreso.completado else "No",
                progreso.fecha_inicio.strftime('%Y-%m-%d %H:%M'),
                progreso.fecha_completado.strftime('%Y-%m-%d %H:%M') if progreso.fecha_completado else 'N/A'
            ])
        
        return response


@admin.register(ModuloCompletado)
class ModuloCompletadoAdmin(admin.ModelAdmin):
    """Registro de módulos completados"""
    list_display = ('estudiante_nombre', 'modulo_info', 'fecha_completado')
    list_filter = ('fecha_completado', 'modulo__curso')
    search_fields = ('progreso__estudiante__nombre', 'modulo__titulo')
    readonly_fields = ('fecha_completado',)
    ordering = ('-fecha_completado',)
    
    def estudiante_nombre(self, obj):
        return obj.progreso.estudiante.nombre
    estudiante_nombre.short_description = "Estudiante"
    
    def modulo_info(self, obj):
        return f"{obj.modulo.curso.emoji} {obj.modulo.titulo}"
    modulo_info.short_description = "Módulo"


class ResultadoExamenAdmin(admin.ModelAdmin):
    """Resultados de exámenes"""
    list_display = ('estudiante', 'examen_info', 'puntaje_badge', 'aprobado_badge', 'fecha_realizado')
    list_filter = ('aprobado', 'examen__curso', 'fecha_realizado')
    search_fields = ('estudiante__nombre', 'estudiante__telefono', 'examen__curso__nombre')
    readonly_fields = ('fecha_realizado', 'respuestas', 'feedback')
    ordering = ('-fecha_realizado',)
    
    fieldsets = (
        ('👤 Estudiante y Examen', {
            'fields': ('estudiante', 'examen')
        }),
        ('📊 Resultado', {
            'fields': ('puntaje', 'aprobado')
        }),
        ('📝 Respuestas y Retroalimentación', {
            'fields': ('respuestas', 'feedback'),
            'classes': ('collapse',)
        }),
        ('📅 Fecha', {
            'fields': ('fecha_realizado',)
        }),
    )
    
    def examen_info(self, obj):
        return f"{obj.examen.curso.emoji} {obj.examen.curso.nombre}"
    examen_info.short_description = "Examen"
    
    def puntaje_badge(self, obj):
        if obj.puntaje >= 80:
            color = '#4caf50'
        elif obj.puntaje >= 70:
            color = '#ff9800'
        else:
            color = '#f44336'
        return format_html(
            '<span style="background:{};color:white;padding:6px 12px;border-radius:12px;font-weight:bold;font-size:14px;">{}/100</span>',
            color, obj.puntaje
        )
    puntaje_badge.short_description = "Puntaje"
    
    def aprobado_badge(self, obj):
        if obj.aprobado:
            return format_html('<span style="background:#4caf50;color:white;padding:4px 12px;border-radius:12px;">✅ APROBADO</span>')
        return format_html('<span style="background:#f44336;color:white;padding:4px 12px;border-radius:12px;">❌ REPROBADO</span>')
    aprobado_badge.short_description = "Estado"


# Personalizar el admin site
admin.site.site_header = "eki - Chatbot Agro 🌱"
admin.site.site_title = "Administración eki"
admin.site.index_title = "Panel de Control - Chatbot Educativo"


from core.admin.modulo_inlines import (  # noqa: F401
    ArchivoModuloInline,
    ModuloAdminForm,
    PasoModuloForm,
    PasoModuloInline,
    PasoModuloInlineFormSet,
    PreguntaModuloInline,
    SeccionModuloForm,
    SeccionModuloInline,
    SeccionModuloInlineFormSet,
)

from core.admin.modulo_admin import ModuloAdmin  # noqa: F401
