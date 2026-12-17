"""Columnas CRM del listado de estudiantes (extracto R6, solo movimiento)."""
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from unfold.decorators import display

from core.admin.estudiantes_crm import (
    clasificar_estado,
    iniciales,
    texto_actividad,
    tono_organizacion,
)
from core.admin.estudiantes_form_plan import etiquetas_plan_pagina
from core.admin.estudiantes_listado import (
    _html_nota,
    _phone_id_corto,
    elegir_progreso_lista,
)


class EstudianteColumnasCrmMixin:
    def _estado_crm(self, obj):
        elegido, _extra = elegir_progreso_lista(
            obj.progresos.all(),
            getattr(self, '_eki_curso_filter', ''),
        )
        completo = False
        fecha = None
        n_ok = 0
        if elegido is not None:
            fecha = elegido.fecha_ultimo_avance
            n_ok = getattr(elegido, '_n_completados', 0) or 0
            completo = bool(elegido.completado) or bool(self._enlace_diploma(obj, elegido.curso_id))
        return clasificar_estado(
            estado_chat=getattr(obj, 'estado_chat', ''),
            ultima_entrada=getattr(obj, '_crm_ultima', None),
            completo=completo,
            fecha_avance=fecha,
            n_completados=n_ok,
        )

    @display(description='Estudiante', ordering='nombre')
    def crm_estudiante(self, obj):
        if not obj or not obj.pk:
            return '—'
        ficha = reverse('admin:core_estudiante_change', args=[obj.pk])
        telefono = obj.telefono or 'sin teléfono'
        nota = _html_nota(obj)
        return format_html(
            '<span class="eki-crm-persona">'
            '<span class="eki-crm-avatar" style="background:{}">{}</span>'
            '<span><a href="{}">{}</a>'
            '<span class="eki-crm-tel">{}</span>{}</span></span>',
            tono_organizacion(obj.cliente_id),
            iniciales(obj.nombre),
            ficha,
            obj.nombre or '—',
            telefono,
            nota,
        )

    @display(description='Organización', ordering='cliente__nombre')
    def crm_organizacion(self, obj):
        if obj.cliente_id and obj.cliente:
            return format_html('<span class="eki-crm-orgchip">{}</span>', obj.cliente.nombre)
        return format_html('<span class="eki-crm-orgchip eki-crm-op--sin">Sin organización</span>')

    @display(description='Plan')
    def crm_plan(self, obj):
        texto = getattr(obj, '_op_visible', None)
        if texto is None:
            texto = etiquetas_plan_pagina([obj]).get(obj.pk, 'Sin plan')
        if texto == 'Sin plan':
            return format_html('<span class="eki-crm-vacio">Sin plan</span>')
        return texto

    @display(description='Curso y avance')
    def crm_curso(self, obj):
        elegido, extra = elegir_progreso_lista(
            obj.progresos.all(),
            getattr(self, '_eki_curso_filter', ''),
        )
        if elegido is None or not elegido.curso_id:
            return format_html('<span class="eki-crm-vacio">Sin curso</span>')
        n_ok = getattr(elegido, '_n_completados', 0) or 0
        n_tot = getattr(elegido, '_n_publicados', None)
        if n_tot is None:
            n_tot = getattr(elegido, '_n_mods', 0) or 0
        diploma = self._enlace_diploma(obj, elegido.curso_id)
        if elegido.completado or diploma:
            texto = 'Completado'
            pct = 100
        elif n_tot:
            texto = f'Mód. {n_ok}/{n_tot}'
            pct = int(n_ok * 100 / n_tot)
        else:
            texto = 'Sin iniciar'
            pct = 0
        extra_html = ''
        if extra:
            extra_html = format_html(' <span class="eki-crm-extra">+{} más</span>', extra)
        return format_html(
            '<div class="eki-crm-curso-celda"><div>{} · {}{}{}</div>'
            '<span class="eki-crm-fila-bar" role="progressbar" aria-valuenow="{}" aria-valuemin="0" aria-valuemax="100">'
            '<span style="width:{}%"></span></span></div>',
            elegido.curso.nombre,
            texto,
            extra_html,
            diploma,
            pct,
            pct,
        )

    @display(description='Estado chat (espejo)', ordering='estado_chat')
    def crm_estado_chat_espejo(self, obj):
        """Columna compartida en Estudiante; las filas por línea están al lado."""
        return self.estado_chat_celda(obj)

    @display(description='Estado por línea')
    def crm_estados_linea(self, obj):
        if not obj or not obj.pk:
            return '—'
        filas = sorted(obj.estados_linea.all(), key=lambda f: f.phone_id or '')
        if not filas:
            return format_html('<span class="eki-crm-vacio">sin fila</span>')
        return format_html_join(
            '',
            '<div class="eki-est-meta" title="Phone id {}">'
            '<span>{}</span> · chat {} · onboarding {}</div>',
            (
                (
                    fila.phone_id,
                    _phone_id_corto(fila.phone_id),
                    (fila.estado_chat or '').strip() or '—',
                    (fila.estado_onboarding or '').strip() or '—',
                )
                for fila in filas
            ),
        )

    @display(description='Estado')
    def crm_estado(self, obj):
        slug, texto = self._estado_crm(obj)
        return format_html(
            '<span class="eki-crm-chip eki-crm-estado--{}">{}</span>',
            slug,
            texto,
        )

    @display(description='Última actividad', ordering='_crm_ultima')
    def crm_actividad(self, obj):
        return texto_actividad(getattr(obj, '_crm_ultima', None))
