"""Filtros, pestañas y etiquetas del changelist de Plantillas Meta."""
from django.contrib import admin
from django.urls import reverse

from core.campanas.models_campana_meta import PlantillaMeta

ESTADO_LABEL = {
    'APPROVED': 'success',
    'PENDING': 'warning',
    'IN_APPEAL': 'warning',
    'REJECTED': 'danger',
    'ERROR': 'danger',
    'DISABLED': 'danger',
    'PAUSED': 'info',
    'NO_EXISTE': 'info',
    'BORRADOR': 'info',
}


class PlantillaVistaFilter(admin.SimpleListFilter):
    title = 'Vista'
    parameter_name = 'eki_pm'

    def lookups(self, request, model_admin):
        return (
            ('aprobadas', 'Aprobadas'),
            ('pendientes', 'Pendientes'),
            ('rechazadas', 'Rechazadas'),
            ('borradores', 'Borradores'),
            ('importadas', 'Importadas'),
        )

    def queryset(self, request, queryset):
        valor = self.value()
        if valor == 'aprobadas':
            return queryset.filter(estado='APPROVED')
        if valor == 'pendientes':
            return queryset.filter(estado__in=('PENDING', 'IN_APPEAL'))
        if valor == 'rechazadas':
            return queryset.filter(estado='REJECTED')
        if valor == 'borradores':
            return queryset.filter(estado='BORRADOR')
        if valor == 'importadas':
            return queryset.filter(origen='IMPORTADA')
        return queryset


class PlantillaLineaFilter(admin.SimpleListFilter):
    title = 'Línea'
    parameter_name = 'linea'

    def lookups(self, request, model_admin):
        from core.lineas.campana import fichas_admin

        return [(f['phone_id'], f['nombre']) for f in fichas_admin() if f['phone_id']]

    def queryset(self, request, queryset):
        phone = self.value()
        if not phone:
            return queryset
        from core.lineas.campana import waba_de_linea
        from core.lineas.variante import perfil_de
        from core.canal.meta_waba import _waba

        waba = waba_de_linea(phone)
        if not perfil_de(phone).usa_waba_principal:
            if waba:
                return queryset.filter(waba_id=waba)
            principal = _waba()
            if principal:
                return queryset.exclude(waba_id__in=['', principal])
            return queryset.none()
        principal = _waba()
        if principal:
            return queryset.filter(waba_id__in=['', principal])
        return queryset


def tabs_plantilla_meta(request):
    """Pestañas del listado. Vacío fuera de Plantillas Meta."""
    try:
        ruta = reverse('admin:core_plantillameta_changelist')
    except Exception:
        return []
    if not (request.path or '').startswith(str(ruta)):
        return []
    base = PlantillaMeta.objects.all()
    conteos = {
        '': base.count(),
        'aprobadas': base.filter(estado='APPROVED').count(),
        'pendientes': base.filter(estado__in=('PENDING', 'IN_APPEAL')).count(),
        'rechazadas': base.filter(estado='REJECTED').count(),
        'borradores': base.filter(estado='BORRADOR').count(),
        'importadas': base.filter(origen='IMPORTADA').count(),
    }
    vista = request.GET.get('eki_pm') or ''
    if vista not in conteos:
        vista = ''

    def item(clave, titulo):
        enlace = str(ruta) if not clave else f'{ruta}?eki_pm={clave}'
        return {
            'title': f'{titulo} · {conteos[clave]}',
            'link': enlace,
            'active': vista == clave,
            'has_permission': True,
        }

    return [{
        'models': ['core.plantillameta'],
        'items': [
            item('', 'Todas'),
            item('aprobadas', 'Aprobadas'),
            item('pendientes', 'Pendientes'),
            item('rechazadas', 'Rechazadas'),
            item('borradores', 'Borradores'),
            item('importadas', 'Importadas'),
        ],
    }]