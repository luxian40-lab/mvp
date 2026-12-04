"""MediaPaqueteEntrega admin (R6, extraído de campanas.py)."""
from core.admin._common import *  # noqa: F401,F403


@admin.register(MediaPaqueteEntrega)
class MediaPaqueteEntregaAdmin(admin.ModelAdmin):
    """Paquetes media WhatsApp recuperables (fallidos / reintentos)."""

    list_display = (
        'actualizado_en',
        'telefono_corto',
        'estado_badge',
        'error_code',
        'intentos',
        'curso',
        'modulo',
        'whatsapp_log_link',
    )
    list_filter = ('estado', 'error_code', 'actualizado_en')
    search_fields = ('telefono', 'media_url', 'error_code', 'whatsapp_log__mensaje_id')
    readonly_fields = (
        'estudiante',
        'telefono',
        'curso',
        'modulo',
        'whatsapp_log',
        'media_url',
        'estado',
        'intentos',
        'error_code',
        'creado_en',
        'actualizado_en',
    )
    date_hierarchy = 'actualizado_en'
    list_per_page = 50
    ordering = ('-actualizado_en',)
    autocomplete_fields = ['estudiante', 'curso', 'modulo']

    def has_add_permission(self, request):
        return False

    def telefono_corto(self, obj):
        tel = obj.telefono or ''
        if len(tel) < 4:
            return tel or '—'
        return f'...{tel[-4:]}'
    telefono_corto.short_description = 'Tel'

    def estado_badge(self, obj):
        colores = {
            'pendiente': '#ff9800',
            'enviado': '#2196f3',
            'fallido': '#f44336',
            'recuperado': '#2e7d32',
        }
        color = colores.get(obj.estado, '#999')
        return format_html(
            '<span style="background:{};color:white;padding:3px 8px;border-radius:12px;font-size:11px;">{}</span>',
            color,
            obj.get_estado_display(),
        )
    estado_badge.short_description = 'Estado'

    def whatsapp_log_link(self, obj):
        if not obj.whatsapp_log_id:
            return '—'
        url = reverse('admin:core_whatsapplog_change', args=[obj.whatsapp_log_id])
        return format_html('<a href="{}">#{}</a>', url, obj.whatsapp_log_id)
    whatsapp_log_link.short_description = 'WhatsappLog'