"""Pestañas Unfold del listado de Campañas Meta."""
from django.urls import reverse

from core.campanas.models_campana_meta import CampanaMeta


def tabs_campana_meta(request):
    try:
        ruta = reverse('admin:core_campanameta_changelist')
    except Exception:
        return []
    if not (request.path or '').startswith(str(ruta)):
        return []
    from core.campanas.campana_audiencia import conteos_estado

    conteos = conteos_estado(CampanaMeta.objects.all())
    vista = request.GET.get('eki_cm') or ''
    if vista not in conteos:
        vista = ''

    def item(clave, titulo):
        enlace = str(ruta) if not clave else f'{ruta}?eki_cm={clave}'
        return {
            'title': f'{titulo} · {conteos[clave]}',
            'link': enlace,
            'active': vista == clave,
            'has_permission': True,
        }

    return [{
        'models': ['core.campanameta'],
        'items': [
            item('', 'Todas'),
            item('borradores', 'Borradores'),
            item('programadas', 'Programadas'),
            item('enviadas', 'Enviadas'),
            item('errores', 'Con errores'),
        ],
    }]