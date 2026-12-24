"""Helpers del dashboard unificado (filtros cursos, pulso/NPS, learning extra)."""
from datetime import timedelta

from ..models import Cliente, Curso

_NPS_VACIO = {
    'nps': None,
    'nps_n': 0,
    'nps_promotores': 0,
    'nps_pasivos': 0,
    'nps_detractores': 0,
}


def _cursos_selector_analitica(*, cliente_id=None, para_embudo=False):
    """Lista de cursos del filtro.

    Sin cliente, el embudo no lista el carrusel de Formación.
    Con cliente, el embudo sí incluye el curso general en el que esa gente está inscrita.
    """
    from django.db.models import Q

    qs = Curso.objects.filter(activo=True).select_related('cliente')
    if cliente_id and para_embudo:
        from core.models import ProgresoEstudiante

        con_gente = ProgresoEstudiante.objects.filter(
            estudiante__cliente_id=cliente_id,
            estudiante__activo=True,
        ).values('curso_id')
        qs = qs.filter(Q(cliente_id=cliente_id) | Q(pk__in=con_gente))
    elif cliente_id:
        qs = qs.filter(cliente_id=cliente_id)
    elif para_embudo:
        qs = qs.exclude(Q(cliente__isnull=True) & Q(catalogo_menu=True))
    return qs.order_by('cliente__nombre', 'orden', 'nombre', 'id')


def _charts_y_nps_pulso(
    *,
    estudiantes_q,
    whatsapp_q,
    fecha_fin_dt,
    cliente_id,
    curso_id,
    fecha_inicio_dt,
):
    """Series del Pulso + NPS (fuera del cuerpo para no engordar el contexto)."""
    from django.db.models import Count
    from django.db.models.functions import TruncDate
    from django.utils import timezone

    from core.analitica.nps_cierre import nps_campos_contexto

    ubicaciones_municipio = (
        estudiantes_q.exclude(municipio__isnull=True)
        .exclude(municipio='')
        .values('municipio')
        .annotate(total=Count('id'))
        .order_by('-total')[:10]
    )
    chart_ubicaciones_labels = [u['municipio'] for u in ubicaciones_municipio]
    chart_ubicaciones_values = [u['total'] for u in ubicaciones_municipio]

    hoy = fecha_fin_dt or timezone.localdate()
    hace_7_dias = hoy - timedelta(days=6)
    mensajes_por_dia = (
        whatsapp_q.filter(fecha__date__gte=hace_7_dias, fecha__date__lte=hoy)
        .annotate(dia=TruncDate('fecha'))
        .values('dia')
        .annotate(total=Count('id'))
        .order_by('dia')
    )
    mensajes_por_dia_map = {m['dia']: int(m['total']) for m in mensajes_por_dia}
    chart_labels = []
    chart_values = []
    for i in range(7):
        dia = hoy - timedelta(days=6 - i)
        chart_labels.append(dia.strftime('%d/%m'))
        chart_values.append(int(mensajes_por_dia_map.get(dia, 0)))

    tipos_msg = whatsapp_q.values('tipo').annotate(total=Count('id')).order_by('-total')
    chart_tipos_labels = [t['tipo'] or 'Otro' for t in tipos_msg]
    chart_tipos_values = [int(t['total']) for t in tipos_msg]
    nps_ctx = nps_campos_contexto(
        cliente_id=cliente_id,
        curso_id=curso_id,
        fecha_inicio=fecha_inicio_dt,
        fecha_fin=fecha_fin_dt,
    )
    return {
        'ubicaciones_municipio': ubicaciones_municipio,
        'chart_ubicaciones_labels': chart_ubicaciones_labels,
        'chart_ubicaciones_values': chart_ubicaciones_values,
        'chart_labels': chart_labels,
        'chart_values': chart_values,
        'chart_tipos_labels': chart_tipos_labels,
        'chart_tipos_values': chart_tipos_values,
        'nps_ctx': nps_ctx,
    }


def _adjuntar_learning_extra(
    context,
    *,
    learning_section,
    cliente_id,
    curso_id,
    grupo_id,
    fecha_inicio_dt,
    fecha_fin_dt,
):
    """Embudo, videos y franja Programa (portal) sin engordar el constructor."""
    context['embudo_learning'] = None
    if learning_section == 'embudo' and curso_id:
        from core.puentes import embudo_posicion_hoy_por_curso

        context['embudo_learning'] = embudo_posicion_hoy_por_curso(
            curso_id=curso_id,
            cliente_id=cliente_id,
            grupo_id=grupo_id,
        )

    context['video_reporte'] = None
    if learning_section == 'videos':
        from core.curso.video_links import reporte_aperturas_video

        context['video_reporte'] = reporte_aperturas_video(
            curso_id=curso_id,
            cliente_id=cliente_id,
            fecha_inicio=fecha_inicio_dt,
            fecha_fin=fecha_fin_dt,
        )

    context['programa_uso'] = None
    context['programa_cursos'] = None
    if learning_section == 'reportes' and cliente_id:
        org = Cliente.objects.filter(pk=cliente_id).first()
        if org:
            from core.puentes import programa_reportes_admin

            uso, cursos = programa_reportes_admin(org, grupo_id=grupo_id)
            context['programa_uso'] = uso
            context['programa_cursos'] = cursos