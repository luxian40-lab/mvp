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

from core.admin.modulo_admin import ModuloAdmin  # noqa: F401
