"""EnvioLog admin (R6, extraído de campanas.py)."""
from core.admin._common import *  # noqa: F401,F403

@admin.register(EnvioLog)
class EnvioLogAdmin(admin.ModelAdmin):
    """Historial de envíos de campañas"""
    list_display = ('campana_nombre', 'estudiante_info', 'estado_badge', 'fecha_envio')
    list_filter = ('estado', 'campana', 'fecha_envio')
    search_fields = ('estudiante__nombre', 'estudiante__cedula', 'estudiante__telefono', 'campana__nombre')
    readonly_fields = ('campana', 'estudiante', 'estado', 'respuesta_api', 'fecha_envio')
    date_hierarchy = 'fecha_envio'
    list_per_page = 50
    
    fieldsets = (
        ('📤 Información del Envío', {
            'fields': ('campana', 'estudiante', 'fecha_envio')
        }),
        ('📊 Estado', {
            'fields': ('estado', 'respuesta_api')
        }),
    )
    
    def campana_nombre(self, obj):
        return format_html(
            '<strong>{}</strong><br><small style="color:#666;">{}</small>',
            obj.campana.nombre,
            obj.campana.plantilla.nombre_interno if obj.campana.plantilla else ''
        )
    campana_nombre.short_description = "Campaña"
    
    def estudiante_info(self, obj):
        return format_html(
            '<strong>{}</strong><br><small style="color:#666;">📱 +{}</small>',
            obj.estudiante.nombre,
            obj.estudiante.telefono
        )
    estudiante_info.short_description = "Estudiante"
    
    def estado_badge(self, obj):
        colores = {
            'ENVIADO': ('#e8f5e9', '#2e7d32'),
            'FALLIDO': ('#ffebee', '#c62828'),
            'PENDIENTE': ('#fff3e0', '#e65100'),
        }
        bg, color = colores.get(obj.estado, ('#f5f5f5', '#666'))
        return format_html(
            '<span style="background:{};color:{};padding:4px 10px;border-radius:12px;font-size:11px;font-weight:bold;">{}</span>',
            bg, color, obj.estado
        )
    estado_badge.short_description = "Estado"


