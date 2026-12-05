"""Filtros y querysets base del dashboard de métricas admin (extracto R6)."""
from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone as dj_tz

from core.models import Cliente, Estudiante, ProgresoEstudiante, WhatsappLog


@dataclass
class DashboardMetricasScopes:
    cliente_filtro: int | None
    grupo_filtro: int | None
    ahora_tz: object
    hace_1_dia: object
    hace_7_dias: object
    hace_30_dias: object
    hace_90_dias: object
    clientes_q: object
    estudiantes_q: object
    progresos_q: object
    whatsapp_q: object
    telefonos_estudiantes: list


def parse_dashboard_metricas_filtros(request):
    cliente_filtro_raw = (request.GET.get('cliente') or '').strip()
    cliente_filtro = int(cliente_filtro_raw) if cliente_filtro_raw.isdigit() else None
    grupo_filtro_raw = (request.GET.get('grupo') or '').strip()
    grupo_filtro = int(grupo_filtro_raw) if grupo_filtro_raw.isdigit() else None
    return cliente_filtro, grupo_filtro


def construir_dashboard_metricas_scopes(cliente_filtro, grupo_filtro) -> DashboardMetricasScopes:
    ahora_tz = dj_tz.now()
    hace_1_dia = ahora_tz - timedelta(days=1)
    hace_7_dias = ahora_tz - timedelta(days=7)
    hace_30_dias = ahora_tz - timedelta(days=30)
    hace_90_dias = ahora_tz - timedelta(days=90)

    clientes_q = Cliente.objects.all()
    if cliente_filtro:
        clientes_q = clientes_q.filter(id=cliente_filtro)

    estudiantes_q = Estudiante.objects.all()
    if cliente_filtro:
        estudiantes_q = estudiantes_q.filter(cliente_id=cliente_filtro)
    if grupo_filtro:
        estudiantes_q = estudiantes_q.filter(grupos__id=grupo_filtro).distinct()

    progresos_q = ProgresoEstudiante.objects.all()
    if cliente_filtro:
        progresos_q = progresos_q.filter(estudiante__cliente_id=cliente_filtro)
    if grupo_filtro:
        progresos_q = progresos_q.filter(estudiante__grupos__id=grupo_filtro).distinct()

    telefonos_estudiantes = list(
        estudiantes_q.exclude(telefono__isnull=True).exclude(telefono='').values_list('telefono', flat=True)
    )
    whatsapp_q = WhatsappLog.objects.all()
    if cliente_filtro:
        whatsapp_q = whatsapp_q.filter(
            Q(telefono__in=telefonos_estudiantes) | Q(estudiante__cliente_id=cliente_filtro)
        ).distinct()

    return DashboardMetricasScopes(
        cliente_filtro=cliente_filtro,
        grupo_filtro=grupo_filtro,
        ahora_tz=ahora_tz,
        hace_1_dia=hace_1_dia,
        hace_7_dias=hace_7_dias,
        hace_30_dias=hace_30_dias,
        hace_90_dias=hace_90_dias,
        clientes_q=clientes_q,
        estudiantes_q=estudiantes_q,
        progresos_q=progresos_q,
        whatsapp_q=whatsapp_q,
        telefonos_estudiantes=telefonos_estudiantes,
    )