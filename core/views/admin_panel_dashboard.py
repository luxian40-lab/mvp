"""Vista unificada del dashboard admin (Analítica ops)."""
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.shortcuts import render

from core.admin_vistas.dashboard_unificado import _construir_dashboard_unificado_contexto


@staff_member_required
def dashboard_unificado(request):
    """
    Dashboard profesional unificado de eki.
    Métricas reales: cursos, clientes, estudiantes, certificados, gamificación,
    WhatsApp, IA, y progreso educativo.
    """
    from core.domains.dashboard import resolve_dashboard_tab, resolve_learning_section

    _tab = resolve_dashboard_tab(request.GET.get('tab'))
    _section = resolve_learning_section(_tab, request.GET.get('section'))
    _exportar = (request.GET.get('exportar') or '').strip().lower()
    _exportando = _exportar in ('excel', 'pdf')
    # Detalle pesado solo con ?detalle=1 o Excel (antes: siempre en Reportes → Analítica lenta).
    _quiere_detalle = (request.GET.get('detalle') or '').strip() in ('1', 'true', 'si', 'sí')
    context, resumen_payload = _construir_dashboard_unificado_contexto(
        request,
        incluir_detalle=_exportando or _quiere_detalle,
    )
    context['detalle_cargado'] = bool(_exportando or _quiere_detalle)

    # --- Excel / PDF (Portfolio-Glance + pestañas de exploración) ---
    if _exportar == 'excel':
        from analytics.exports import export_dashboard_excel

        return export_dashboard_excel(
            context=context,
            resumen_payload=resumen_payload,
            tab=context.get('tab_actual', 'learning'),
            learning_section=context.get('learning_section', 'reportes'),
        )
    if _exportar == 'pdf':
        from analytics.exports import export_dashboard_pdf

        return export_dashboard_pdf(
            context=context,
            tab=context.get('tab_actual', 'portfolio'),
        )

    tab = context.get('tab_actual')
    if tab == 'portfolio':
        plantilla = 'admin/analitica/ficha.html'
    elif tab == 'learning' and context.get('learning_section') == 'embudo':
        plantilla = 'admin/analitica/embudo.html'
    else:
        plantilla = 'admin/dashboard.html'
    return render(request, plantilla, context)


@staff_member_required
def dashboard_unificado_resumen_data(request):
    """Endpoint JSON para refresco en tiempo real del Resumen Ejecutivo."""
    _, payload = _construir_dashboard_unificado_contexto(request, incluir_detalle=False)
    return JsonResponse(payload)