"""Sistema: señales territoriales y conservación de datos. Sin el panel de analítica."""

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render


@staff_member_required
def sistema_conservacion_view(request):
    dias = int(getattr(settings, 'LOG_RETENCION_DIAS', 0) or 0)
    return render(
        request,
        'admin/sistema_conservacion.html',
        {
            'title': 'Señales y conservación',
            'retencion_dias': dias,
            'anonimiza': dias > 0,
        },
    )
