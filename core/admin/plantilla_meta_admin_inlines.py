"""Inlines de ficha PlantillaMeta (campañas y tarjetas carrusel)."""
from django.contrib import admin

from core.campanas.models_campana_meta import CampanaMeta, TarjetaPlantillaMeta


class CampanasDePlantillaInline(admin.TabularInline):
    model = CampanaMeta
    extra = 0
    can_delete = False
    show_change_link = True
    fields = ('nombre', 'estado_en_linea', 'embudo_en_linea')
    readonly_fields = ('nombre', 'estado_en_linea', 'embudo_en_linea')
    tab = True
    verbose_name = 'Campaña'
    verbose_name_plural = 'Campañas'

    def has_add_permission(self, request, obj=None):
        return False

    def estado_en_linea(self, obj):
        from core.campanas.campana_audiencia import estado_campana

        if not obj or not obj.pk:
            return '—'
        return estado_campana(obj)[1]
    estado_en_linea.short_description = 'Estado'

    def embudo_en_linea(self, obj):
        from core.campanas.campana_audiencia import embudo, texto_embudo

        if not obj or not obj.pk:
            return '—'
        datos = embudo(obj)
        return f'{texto_embudo(datos)} · Fallidos {datos["fallidos"]}'
    embudo_en_linea.short_description = 'Resultado'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('plantilla')


class TarjetaPlantillaMetaInline(admin.TabularInline):
    model = TarjetaPlantillaMeta
    extra = 0
    fields = (
        'orden',
        'titulo',
        'cuerpo',
        'boton_ver_texto',
        'boton_info_texto',
        'info_url',
    )