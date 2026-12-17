"""Celdas y enlaces de la ficha del estudiante (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403
from core.admin.estudiantes_listado import (
    detalle_progreso,
    elegir_progreso_lista,
    etiqueta_estado_chat,
)


class EstudianteCeldasMixin:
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

    def total_mensajes(self, obj):
        """Cuenta cuántos mensajes ha enviado el estudiante"""
        count = WhatsappLog.objects.filter(telefono=obj.telefono).count()
        return format_html(
            '<span style="background:#e3f2fd;padding:4px 8px;border-radius:4px;">{} mensajes</span>',
            count
        )
    total_mensajes.short_description = "💬 Total"
