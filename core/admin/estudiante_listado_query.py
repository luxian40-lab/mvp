"""Búsqueda y queryset del listado de estudiantes (extracto R6, solo movimiento)."""
import logging

from core.admin._common import *  # noqa: F401,F403
from core.admin.estudiantes_crm import (
    anotar_progresos_lista,
    anotar_ultima_entrada,
    anotar_ultima_nota,
    datos_crm,
    org_en_request,
    clave_crm,
)
from django.db.models import Prefetch, Q
from core.admin.estudiantes_form_plan import etiquetas_plan_pagina

logger = logging.getLogger(__name__)


class EstudianteListadoQueryMixin:
    def get_list_display(self, request):
        columnas = list(self.list_display)
        if org_en_request(request.GET) is not None and 'crm_organizacion' in columnas:
            columnas.remove('crm_organizacion')
        return columnas

    def get_search_results(self, request, queryset, search_term):
        termino = (search_term or '').strip()
        if len(termino) == 4 and termino.isdigit():
            return queryset.filter(
                Q(telefono__endswith=termino)
                | Q(nombre__icontains=termino)
                | Q(cedula__icontains=termino)
                | Q(cliente__nombre__icontains=termino)
            ), True
        return super().get_search_results(request, queryset, search_term)



    def get_queryset(self, request):
        from core.conversacion.estado_linea import EstadoLinea
        from core.certificados.models_certificados import Certificado

        self._eki_curso_filter = (request.GET.get('curso') or '').strip()
        cert_qs = Certificado.objects.filter(emitido=True, anulado=False).only(
            'id', 'estudiante_id', 'curso_id', 'emitido', 'anulado',
            'fecha_emision', 'creado_en',
        )
        linea_qs = EstadoLinea.objects.only(
            'estudiante_id', 'phone_id', 'estado_chat', 'estado_onboarding',
        ).order_by('phone_id')
        qs = super().get_queryset(request).prefetch_related(
            Prefetch('progresos', queryset=anotar_progresos_lista()),
            Prefetch('certificados', queryset=cert_qs),
            Prefetch('estados_linea', queryset=linea_qs),
        )
        return anotar_ultima_nota(anotar_ultima_entrada(qs))

    def changelist_view(self, request, extra_context=None):
        if request.GET.get('crm_refresh') == '1':
            from django.core.cache import cache

            try:
                cache.delete(clave_crm(request))
            except Exception:
                logger.exception('crm_cache_borrar')
            params = request.GET.copy()
            params.pop('crm_refresh', None)
            destino = request.path
            encoded = params.urlencode()
            if encoded:
                destino = f'{destino}?{encoded}'
            return redirect(destino)
        response = super().changelist_view(request, extra_context=extra_context)
        contexto = getattr(response, 'context_data', None)
        if not contexto:
            return response
        cl = contexto.get('cl')
        if cl is not None:
            contexto['eki_crm'] = datos_crm(self, request, cl)
            etiquetas = etiquetas_plan_pagina(cl.result_list)
            for est in cl.result_list:
                est._op_visible = etiquetas.get(est.pk, 'Sin plan')
        return response
