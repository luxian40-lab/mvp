"""Export Excel del dashboard de métricas admin (extracto R6)."""
from datetime import timedelta

import openpyxl
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q
from django.utils import timezone as dj_tz

from core.analitica.dashboard_avanzado_excel_bot import rellenar_hoja_bot_comercial_metricas
from core.analitica.dashboard_avanzado_excel_estudiantes import rellenar_hoja_estudiantes_metricas
from core.analitica.dashboard_avanzado_excel_progreso import rellenar_hoja_progreso_metricas
from core.analitica.dashboard_avanzado_excel_resumen import rellenar_hoja_resumen_metricas
from core.analitica.dashboard_avanzado_excel_respuesta import respuesta_workbook_metricas_excel
from core.analitica.dashboard_avanzado_excel_whatsapp import rellenar_hoja_whatsapp_logs_metricas
from core.models import Estudiante, ProgresoEstudiante, WhatsappLog


@staff_member_required
def exportar_metricas_excel(request):
    cliente_raw = (request.GET.get('cliente') or '').strip()
    cliente_id = int(cliente_raw) if cliente_raw.isdigit() else None
    grupo_raw = (request.GET.get('grupo') or '').strip()
    grupo_id = int(grupo_raw) if grupo_raw.isdigit() else None
    ahora = dj_tz.now()
    hace_30 = ahora - timedelta(days=30)

    estudiantes_q = Estudiante.objects.all().select_related('cliente')
    if cliente_id:
        estudiantes_q = estudiantes_q.filter(cliente_id=cliente_id)
    if grupo_id:
        estudiantes_q = estudiantes_q.filter(grupos__id=grupo_id).distinct()
    telefonos = list(estudiantes_q.exclude(telefono__isnull=True).exclude(telefono='').values_list('telefono', flat=True))

    whatsapp_q = WhatsappLog.objects.all()
    if cliente_id:
        whatsapp_q = whatsapp_q.filter(Q(telefono__in=telefonos) | Q(estudiante__cliente_id=cliente_id)).distinct()

    progresos_q = ProgresoEstudiante.objects.all().select_related(
        'estudiante', 'curso', 'modulo_actual', 'paso_evaluacion_paso', 'paso_evaluacion_paso__seccion'
    )
    if cliente_id:
        progresos_q = progresos_q.filter(estudiante__cliente_id=cliente_id)
    if grupo_id:
        progresos_q = progresos_q.filter(estudiante__grupos__id=grupo_id).distinct()

    wb = openpyxl.Workbook()
    rellenar_hoja_resumen_metricas(
        wb, grupo_id=grupo_id, estudiantes_q=estudiantes_q, whatsapp_q=whatsapp_q, progresos_q=progresos_q
    )
    rellenar_hoja_estudiantes_metricas(wb, estudiantes_q=estudiantes_q, whatsapp_q=whatsapp_q, progresos_q=progresos_q)
    rellenar_hoja_progreso_metricas(wb, progresos_q=progresos_q)
    rellenar_hoja_whatsapp_logs_metricas(wb, whatsapp_q=whatsapp_q, hace_30=hace_30)
    rellenar_hoja_bot_comercial_metricas(wb, whatsapp_q=whatsapp_q)
    return respuesta_workbook_metricas_excel(wb, cliente_id=cliente_id, grupo_id=grupo_id, ahora=ahora)
