"""Columnas del listado de cursos (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class CursoColumnasListadoMixin:
    def cliente_nombre(self, obj):
        """Muestra si es curso específico de un cliente"""
        if obj.cliente:
            return obj.cliente.nombre
        return format_html('<span style="color:#999;font-style:italic;">General (eki)</span>')
    cliente_nombre.short_description = "Organización"

    def logo_org(self, obj):
        from core.admin.clientes import ClienteAdmin

        cli = getattr(obj, 'cliente', None)
        if not cli:
            return '—'
        return ClienteAdmin.logo_thumb(self, cli)
    logo_org.short_description = ''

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
