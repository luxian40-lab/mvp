from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin

from core.lineas.modelo import LineaWhatsapp

_LINEAS_BD_AYUDA = _(
    'Con EKI_LINEAS_BD_ENABLED apagado (valor habitual en producción), guardar una fila '
    'no reemplaza las variables de entorno ni cambia qué línea manda los envíos. '
    'Para producción real desde la base, enciende el flag y deja al menos una fila activa. '
    'El estado leído del entorno está en Mensajería → Estado de líneas.'
)


@admin.register(LineaWhatsapp)
class LineaWhatsappAdmin(ModelAdmin):
    list_display = ('nombre', 'e164', 'phone_id', 'uso', 'waba_id', 'cliente', 'activo', 'orden')
    list_filter = ('uso', 'activo')
    search_fields = ('nombre', 'e164', 'phone_id', 'waba_id')
    list_select_related = ('cliente',)
    raw_id_fields = ('cliente',)
    filter_horizontal = ('cursos',)
    readonly_fields = ('creado_en', 'actualizado_en')
    fieldsets = (
        (
            None,
            {
                'fields': ('nombre', 'e164', 'phone_id', 'uso', 'activo', 'orden'),
                'description': _LINEAS_BD_AYUDA,
            },
        ),
        ('Cursos', {'fields': ('cursos',)}),
        ('Cuenta', {'fields': ('waba_id', 'cliente')}),
        ('Registro', {'fields': ('creado_en', 'actualizado_en')}),
    )
