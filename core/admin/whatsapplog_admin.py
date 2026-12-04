"""WhatsappLog admin (R6, extraído de campanas.py)."""
from core.admin._common import *  # noqa: F401,F403

class WhatsappLogHoyFilter(admin.SimpleListFilter):
    """Mensajes del día (triage rápido)."""

    title = 'Hoy'
    parameter_name = 'hoy'

    def lookups(self, request, model_admin):
        return [('1', 'Solo hoy')]

    def queryset(self, request, queryset):
        if self.value() == '1':
            from django.utils import timezone

            return queryset.filter(fecha__date=timezone.localdate())
        return queryset


class CodigoTwilioWhatsappFilter(admin.SimpleListFilter):
    """Filtra WhatsappLog por código Twilio en error_detalle (ops triage)."""

    title = 'Código Twilio'
    parameter_name = 'codigo_twilio'

    def __init__(self, request, params, model, model_admin):
        self._request = request
        super().__init__(request, params, model, model_admin)

    def lookups(self, request, model_admin):
        from core.canal.twilio_media import CODIGOS_ERROR_TWILIO_OPS

        labels = {
            '63019': '63019 media URL/MIME',
            '63021': '63021 video codec',
            '63005': '63005 canal rechazó',
            '21610': '21610 opt-out',
            '63016': '63016 ventana 24h',
        }
        items = [(c, labels.get(c, c)) for c in CODIGOS_ERROR_TWILIO_OPS]
        items.extend([
            ('otro', 'Otro (con detalle)'),
            ('vacio', 'Sin error_detalle'),
            ('fallos', 'Fallos entrega (UNDELIVERED/FAILED/ERROR)'),
        ])
        return items

    def _valor(self):
        val = self.value()
        if val:
            return val
        req = getattr(self, '_request', None)
        if req is not None:
            return (req.GET.get(self.parameter_name) or '').strip() or None
        return None

    def queryset(self, request, queryset):
        from django.db.models import Q

        from core.canal.twilio_media import CODIGOS_ERROR_TWILIO_OPS

        val = self._valor()
        if not val:
            return queryset
        if val == 'fallos':
            return queryset.filter(estado__in=('UNDELIVERED', 'FAILED', 'ERROR'))
        if val == 'vacio':
            return queryset.filter(Q(error_detalle__isnull=True) | Q(error_detalle=''))
        if val == 'otro':
            qs = queryset.exclude(Q(error_detalle__isnull=True) | Q(error_detalle=''))
            for code in CODIGOS_ERROR_TWILIO_OPS:
                qs = qs.exclude(error_detalle__contains=code)
            return qs
        if val in CODIGOS_ERROR_TWILIO_OPS:
            return queryset.filter(error_detalle__contains=val)
        return queryset


@admin.register(WhatsappLog)
class WhatsappLogAdmin(admin.ModelAdmin):
    """Registro de todas las conversaciones del chatbot"""
    list_display = (
        'fecha',
        'estudiante_nombre',
        'telefono_corto',
        'codigo_twilio_col',
        'estado_badge',
        'conversacion_link',
    )
    list_filter = (
        CodigoTwilioWhatsappFilter,
        WhatsappLogHoyFilter,
        'tipo',
        'estado',
        'fecha',
        'estudiante__activo',
    )
    search_fields = ('telefono', 'mensaje', 'mensaje_id', 'estudiante__nombre', 'error_detalle')
    date_hierarchy = 'fecha'
    list_per_page = 100
    ordering = ('-fecha',)
    readonly_fields = ('fecha', 'mensaje_id', 'estudiante', 'error_detalle')
    actions = ['exportar_conversaciones_excel', 'exportar_conversaciones_csv', 'marcar_como_procesado']
    autocomplete_fields = ['estudiante']

    fieldsets = (
        ('Información del Mensaje', {
            'fields': ('telefono', 'estudiante', 'tipo', 'mensaje', 'estado', 'error_detalle')
        }),
        ('Metadatos', {
            'fields': ('mensaje_id', 'fecha'),
            'classes': ('collapse',)
        }),
    )
    
    def estudiante_nombre(self, obj):
        """Muestra nombre del estudiante si está asignado"""
        if obj.estudiante:
            return obj.estudiante.nombre
        return format_html('<span style="color:#999;font-style:italic;">Sin asignar</span>')
    estudiante_nombre.short_description = "👤 Estudiante"
    estudiante_nombre.admin_order_field = 'estudiante__nombre'
    
    def telefono_corto(self, obj):
        """Muestra solo los últimos 4 dígitos"""
        return f"...{obj.telefono[-4:]}"
    telefono_corto.short_description = "📱"

    def conversacion_link(self, obj):
        from django.urls import reverse

        tel = (obj.telefono or '').strip()
        if not tel:
            return '—'
        url = reverse('conversaciones') + f'?telefono={tel}'
        if obj.estudiante_id:
            url = reverse('conversaciones') + f'?estudiante={obj.estudiante_id}'
        return format_html(
            '<a href="{}" style="font-weight:600;color:#7A4E8E;">Chat</a>',
            url,
        )
    conversacion_link.short_description = 'Inbox'
    
    def tipo_badge(self, obj):
        """Badge visual para tipo de mensaje"""
        if obj.tipo == 'INCOMING':
            return format_html(
                '<span style="background:#4caf50;color:white;padding:3px 8px;border-radius:12px;font-size:11px;">⬇️ RECIBIDO</span>'
            )
        return format_html(
            '<span style="background:#2196f3;color:white;padding:3px 8px;border-radius:12px;font-size:11px;">⬆️ ENVIADO</span>'
        )
    tipo_badge.short_description = "Tipo"
    
    def mensaje_preview(self, obj):
        """Muestra preview del mensaje"""
        texto = obj.mensaje[:60] + "..." if len(obj.mensaje) > 60 else obj.mensaje
        return texto
    mensaje_preview.short_description = "💬 Mensaje"

    def codigo_twilio_col(self, obj):
        from core.canal.twilio_media import codigo_error_twilio_desde_detalle

        code = codigo_error_twilio_desde_detalle(obj.error_detalle)
        if not code:
            return '—'
        if code == 'otro':
            return format_html('<span style="color:#666;">otro</span>')
        color = '#c62828' if code in ('63019', '63021', '63005', '21610', '63016') else '#666'
        return format_html(
            '<span style="font-family:monospace;font-weight:600;color:{};">{}</span>',
            color,
            code,
        )
    codigo_twilio_col.short_description = 'Código'

    def error_preview(self, obj):
        det = (obj.error_detalle or '').strip()
        if not det:
            return '—'
        short = det[:48] + ('…' if len(det) > 48 else '')
        return format_html('<span title="{}">{}</span>', det[:500], short)
    error_preview.short_description = 'Error'

    def estado_badge(self, obj):
        """Badge visual para estado (incluye callbacks Twilio)."""
        estado = (obj.estado or '').upper()
        colores = {
            'RECIBIDO': '#4caf50',
            'RECEIVED': '#4caf50',
            'SENT': '#2196f3',
            'QUEUED': '#ff9800',
            'SENDING': '#ff9800',
            'PENDING': '#ff9800',
            'DELIVERED': '#2e7d32',
            'READ': '#1b5e20',
            'UNDELIVERED': '#f44336',
            'FAILED': '#c62828',
            'ERROR': '#f44336',
        }
        color = colores.get(estado, '#999')
        return format_html(
            '<span style="background:{};color:white;padding:3px 8px;border-radius:12px;font-size:11px;">{}</span>',
            color, obj.estado or '—'
        )
    estado_badge.short_description = "Estado"

    def estado_visual(self, obj):
        """Indicador visual de éxito/error"""
        estado = (obj.estado or '').upper()
        if estado in ('DELIVERED', 'READ', 'RECEIVED', 'RECIBIDO'):
            return format_html('<span style="font-size:18px;color:#4caf50;">✅</span>')
        if estado in ('UNDELIVERED', 'FAILED', 'ERROR'):
            return format_html('<span style="font-size:18px;color:#f44336;">❌</span>')
        if estado in ('SENT', 'QUEUED', 'SENDING', 'PENDING'):
            return format_html('<span style="font-size:18px;color:#ff9800;">⏳</span>')
        return format_html('<span style="font-size:18px;color:#999;">·</span>')
    estado_visual.short_description = "✓"
    
    def actividad_badge(self, obj):
        """Badge de actividad del mensaje"""
        from django.utils import timezone
        from datetime import timedelta
        
        now = timezone.now()
        delta = now - obj.fecha
        
        if delta.total_seconds() < 86400:  # 24 horas
            return format_html('<span style="color:#f44336;font-weight:bold;">🔴 Nueva</span>')
        elif delta.days < 7:
            return format_html('<span style="color:#4caf50;font-weight:bold;">🟢 Activa</span>')
        elif delta.days < 30:
            return format_html('<span style="color:#ff9800;">🟡 Reciente</span>')
        else:
            return format_html('<span style="color:#999;">⚪ Antigua</span>')
    actividad_badge.short_description = "⏰ Actividad"
    
    def get_queryset(self, request):
        """Ordena por fecha descendente por defecto"""
        qs = super().get_queryset(request)
        return qs.order_by('-fecha')
    
    @admin.action(description='📊 Exportar conversaciones a Excel')
    def exportar_conversaciones_excel(self, request, queryset):
        """Exporta conversaciones seleccionadas a archivo Excel"""
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from datetime import datetime
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Conversaciones"
        
        # Encabezados
        headers = ['Fecha', 'Teléfono', 'Tipo', 'Mensaje', 'Estado', 'ID Mensaje', 'Error detalle']
        ws.append(headers)
        
        # Estilo
        header_fill = PatternFill(start_color="2196F3", end_color="2196F3", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
        
        # Datos
        for log in queryset.order_by('fecha'):
            ws.append([
                log.fecha.strftime('%Y-%m-%d %H:%M:%S'),
                log.telefono,
                log.tipo,
                log.mensaje[:500],  # Limitar tamaño
                log.estado,
                log.mensaje_id or 'N/A',
                (log.error_detalle or '')[:500],
            ])
        
        # Ajustar anchos
        ws.column_dimensions['A'].width = 20
        ws.column_dimensions['B'].width = 20
        ws.column_dimensions['C'].width = 12
        ws.column_dimensions['D'].width = 60
        ws.column_dimensions['E'].width = 12
        ws.column_dimensions['F'].width = 35
        ws.column_dimensions['G'].width = 40
        
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        filename = f'conversaciones_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        wb.save(response)
        return response
    
    @admin.action(description='📄 Exportar conversaciones a CSV')
    def exportar_conversaciones_csv(self, request, queryset):
        """Exporta conversaciones seleccionadas a archivo CSV"""
        import csv
        from datetime import datetime
        
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        filename = f'conversaciones_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        writer = csv.writer(response)
        writer.writerow(['Fecha', 'Teléfono', 'Tipo', 'Mensaje', 'Estado', 'ID Mensaje', 'Error detalle'])
        
        for log in queryset.order_by('fecha'):
            writer.writerow([
                log.fecha.strftime('%Y-%m-%d %H:%M:%S'),
                log.telefono,
                log.tipo,
                log.mensaje[:500],
                log.estado,
                log.mensaje_id or 'N/A',
                (log.error_detalle or '')[:500],
            ])
        
        return response
    
    @admin.action(description='✅ Marcar como procesado')
    def marcar_como_procesado(self, request, queryset):
        """Marca mensajes como procesados"""
        actualizado = queryset.filter(estado__in=['RECIBIDO', 'PENDING']).update(estado='SENT')
        self.message_user(request, f'✅ {actualizado} mensaje(s) marcado(s) como procesado', messages.SUCCESS)
