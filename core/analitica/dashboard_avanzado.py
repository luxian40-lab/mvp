"""
Vista de Dashboard con Métricas Visuales
Muestra estadísticas clave del sistema en tiempo real
"""
from django.contrib.admin.views.decorators import staff_member_required
from django.template.response import TemplateResponse

from core.analitica.dashboard_avanzado_excel import exportar_metricas_excel  # noqa: F401
from core.analitica.dashboard_avanzado_metricas_clientes import metricas_dashboard_clientes_estudiantes
from core.analitica.dashboard_avanzado_metricas_contexto import contexto_dashboard_metricas
from core.analitica.dashboard_avanzado_metricas_mensajeria import (
    metricas_dashboard_gei,
    metricas_dashboard_mensajeria,
)
from core.analitica.dashboard_avanzado_metricas_operaciones import (
    alertas_y_kpis_dashboard_metricas,
    metricas_dashboard_operaciones,
)
from core.analitica.dashboard_avanzado_scopes import (
    construir_dashboard_metricas_scopes,
    parse_dashboard_metricas_filtros,
)


@staff_member_required
def dashboard_metricas(request):
    """Dashboard excepcional con métricas completas de control"""
    scopes = construir_dashboard_metricas_scopes(*parse_dashboard_metricas_filtros(request))
    clientes = metricas_dashboard_clientes_estudiantes(scopes)
    mensajeria = metricas_dashboard_mensajeria(scopes)
    gei = metricas_dashboard_gei(scopes)
    operaciones = metricas_dashboard_operaciones(scopes)
    presentacion = alertas_y_kpis_dashboard_metricas(clientes, mensajeria, operaciones)
    context = contexto_dashboard_metricas(scopes, clientes, mensajeria, gei, operaciones, presentacion)
    return TemplateResponse(request, 'admin/dashboard_metricas.html', context)


@staff_member_required
def dashboard_gerencial(request):
    """Dashboard gerencial con vista ejecutiva — mismas métricas, template diferente"""
    response = dashboard_metricas(request)
    response.template_name = 'admin/dashboard_gerencial.html'
    return response