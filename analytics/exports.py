"""
Exportación Excel del dashboard unificado — todas las pestañas y gráficos como datos tabulares.
"""

from __future__ import annotations

from datetime import datetime

import openpyxl
from django.http import HttpResponse
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


HEADER_FILL = PatternFill(start_color='9a6cac', end_color='9a6cac', fill_type='solid')
HEADER_FONT = Font(color='FFFFFF', bold=True)


def _style_header(ws, headers, row=1):
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 20


def _write_kv_sheet(ws, title: str, pairs: list[tuple[str, object]]):
    ws.title = title[:31]
    _style_header(ws, ['Indicador', 'Valor'])
    for idx, (k, v) in enumerate(pairs, 2):
        ws.cell(row=idx, column=1, value=k)
        ws.cell(row=idx, column=2, value=v)


def _write_chart_series(ws, title: str, labels: list, values: list, label_col='Etiqueta', value_col='Valor'):
    ws.title = title[:31]
    _style_header(ws, [label_col, value_col])
    for idx, (lbl, val) in enumerate(zip(labels, values), 2):
        ws.cell(row=idx, column=1, value=lbl)
        ws.cell(row=idx, column=2, value=val)


def _sheet_estudiantes(wb, estudiantes_detalle):
    ws = wb.create_sheet('Estudiantes B2B')
    headers = [
        'Nombre', 'Cédula', 'Teléfono', 'Organización', 'Municipio', 'Grupo(s)', 'Curso',
        'Módulo actual', 'Módulos (total)', 'Módulos drip', 'Estado avance',
        'Avance total %', 'Avance drip (actual) %', 'Puntos',
    ]
    _style_header(ws, headers)
    for row_idx, est in enumerate(estudiantes_detalle, 2):
        ws.cell(row=row_idx, column=1, value=est['nombre'])
        ws.cell(row=row_idx, column=2, value=est['cedula'])
        ws.cell(row=row_idx, column=3, value=est.get('telefono', '-'))
        ws.cell(row=row_idx, column=4, value=est['organizacion'])
        ws.cell(row=row_idx, column=5, value=est['municipio'])
        ws.cell(row=row_idx, column=6, value=est.get('grupos', '-'))
        ws.cell(row=row_idx, column=7, value=est['curso'])
        ws.cell(row=row_idx, column=8, value=est.get('modulo_actual', '-'))
        ws.cell(row=row_idx, column=9, value=est.get('modulos_completados', '-'))
        ws.cell(row=row_idx, column=10, value=est.get('modulos_drip', '-'))
        ws.cell(row=row_idx, column=11, value=est.get('estado_avance', '-'))
        ws.cell(row=row_idx, column=12, value=est.get('avance', 0))
        ws.cell(row=row_idx, column=13, value=est.get('avance_drip', est.get('avance', 0)))
        ws.cell(row=row_idx, column=14, value=est['puntos'])


def _sheet_executive(wb, context, resumen_payload):
    kpis = resumen_payload.get('kpis', {})
    ws_meta = wb.active
    ws_meta.title = 'Executive KPIs'
    meta_pairs = [
        ('Pestaña exportada', 'executive'),
        ('Generado', resumen_payload.get('generated_at', '')),
        ('Organización ID', context.get('cliente_filtro') or 'Todas'),
        ('Curso ID', context.get('curso_filtro') or 'Todos'),
        ('Desde', context.get('fecha_inicio') or '—'),
        ('Hasta', context.get('fecha_fin') or '—'),
        ('Estudiantes activos', kpis.get('total_estudiantes')),
        ('Tasa completación %', kpis.get('tasa_completacion')),
        ('Certificados', kpis.get('total_certificados')),
        ('Cursos activos', kpis.get('total_cursos')),
        ('Organizaciones', kpis.get('total_clientes')),
        ('Leads B2B', kpis.get('total_prospectos')),
        ('Módulos completados', kpis.get('total_modulos_completados')),
        ('Puntos promedio gamificación', kpis.get('puntos_promedio')),
    ]
    _write_kv_sheet(ws_meta, 'Executive KPIs', meta_pairs)

    ws_curso = wb.create_sheet('Progreso por curso')
    _style_header(ws_curso, ['Curso', 'Estudiantes', 'Completados', '%'])
    for row_idx, curso in enumerate(context.get('progreso_por_curso', []), 2):
        total = curso.total_estudiantes or 0
        comp = curso.completados or 0
        pct = round(comp / total * 100, 1) if total else 0
        ws_curso.cell(row=row_idx, column=1, value=curso.nombre)
        ws_curso.cell(row=row_idx, column=2, value=total)
        ws_curso.cell(row=row_idx, column=3, value=comp)
        ws_curso.cell(row=row_idx, column=4, value=pct)

    ws_rank = wb.create_sheet('Ranking gamificación')
    _style_header(ws_rank, ['#', 'Nombre', 'Cédula', 'Puntos', 'Organización'])
    for row_idx, perfil in enumerate(context.get('ranking_gamificacion_completo', [])[:500], 2):
        est = perfil.estudiante
        ws_rank.cell(row=row_idx, column=1, value=row_idx - 1)
        ws_rank.cell(row=row_idx, column=2, value=est.nombre if est else '—')
        ws_rank.cell(row=row_idx, column=3, value=est.cedula if est else '—')
        ws_rank.cell(row=row_idx, column=4, value=perfil.puntos_totales)
        ws_rank.cell(
            row=row_idx, column=5,
            value=est.cliente.nombre if est and est.cliente_id else '—',
        )

    chart_msg = resumen_payload.get('chart_mensajes', {})
    ws_msg = wb.create_sheet('Gráfico mensajes 7d')
    _write_chart_series(
        ws_msg, 'Gráfico mensajes 7d',
        chart_msg.get('labels', []),
        chart_msg.get('values', []),
        'Día', 'Mensajes',
    )

    chart_ubi = resumen_payload.get('chart_ubicaciones', {})
    ws_ubi = wb.create_sheet('Gráfico municipios')
    _write_chart_series(
        ws_ubi, 'Gráfico municipios',
        chart_ubi.get('labels', []),
        chart_ubi.get('values', []),
        'Municipio', 'Estudiantes',
    )

    chart_tipos = resumen_payload.get('chart_tipos', {})
    ws_tipos = wb.create_sheet('Gráfico tipos WA')
    _write_chart_series(
        ws_tipos, 'Gráfico tipos WA',
        chart_tipos.get('labels', []),
        chart_tipos.get('values', []),
        'Tipo mensaje', 'Cantidad',
    )


def _sheet_ai_ops(wb, context, resumen_payload):
    ws = wb.active
    kpis = resumen_payload.get('kpis', {})
    pairs = [
        ('Pestaña exportada', 'ai_ops'),
        ('Mensajes WhatsApp total', kpis.get('total_mensajes_whatsapp')),
        ('Enviados', kpis.get('mensajes_enviados')),
        ('Recibidos', kpis.get('mensajes_recibidos')),
        ('Entregados (DELIVERED)', kpis.get('wa_entregados')),
        ('Leídos (READ)', kpis.get('wa_leidos')),
        ('En tránsito', kpis.get('wa_en_transito')),
        ('Bot comercial enviados', kpis.get('wa_bot_comercial_sent')),
        ('Bot comercial leídos', kpis.get('wa_bot_comercial_read')),
        ('Audios', kpis.get('total_audios')),
        ('Activaciones agentes IA', kpis.get('total_agentes_ia')),
    ]
    _write_kv_sheet(ws, 'AI Ops resumen', pairs)

    chart_msg = resumen_payload.get('chart_mensajes', {})
    ws2 = wb.create_sheet('Actividad 7 días')
    _write_chart_series(ws2, 'Actividad 7 días', chart_msg.get('labels', []), chart_msg.get('values', []))

    chart_tipos = resumen_payload.get('chart_tipos', {})
    ws3 = wb.create_sheet('Tipos mensaje')
    _write_chart_series(ws3, 'Tipos mensaje', chart_tipos.get('labels', []), chart_tipos.get('values', []))

    ws_ev = wb.create_sheet('Eventos IA recientes')
    _style_header(ws_ev, ['Fecha', 'Tipo', 'Trace', 'Agente', 'Canal', 'Regla', 'Input', 'Output'])
    for row_idx, ev in enumerate(context.get('eventos_ia_recientes', [])[:200], 2):
        ws_ev.cell(row=row_idx, column=1, value=ev.created_at.strftime('%Y-%m-%d %H:%M') if ev.created_at else '')
        ws_ev.cell(row=row_idx, column=2, value=ev.get_tipo_display() if hasattr(ev, 'get_tipo_display') else ev.tipo)
        ws_ev.cell(row=row_idx, column=3, value=str(ev.trace_id))
        ws_ev.cell(row=row_idx, column=4, value=ev.agente or '')
        ws_ev.cell(row=row_idx, column=5, value=ev.canal or '')
        ws_ev.cell(row=row_idx, column=6, value=ev.regla_aplicada or '')
        ws_ev.cell(row=row_idx, column=7, value=(ev.input_preview or '')[:300])
        ws_ev.cell(row=row_idx, column=8, value=(ev.output_preview or '')[:300])


def _sheet_commercial(wb, context):
    from core.domains.analytics.metricas import calcular_metricas_nati

    ws = wb.active
    cid = context.get('cliente_filtro')
    desde = context.get('fecha_inicio') or None
    hasta = context.get('fecha_fin') or None
    payload = calcular_metricas_nati(cliente_id=cid, desde=desde, hasta=hasta)

    pairs = [('Pestaña exportada', 'commercial')]
    resumen = payload.get('resumen') or {}
    for k, v in resumen.items():
        pairs.append((k.replace('_', ' ').title(), v))
    pcts = payload.get('porcentajes') or {}
    for k, v in pcts.items():
        pairs.append((f'Pct {k}', v))
    _write_kv_sheet(ws, 'Nati KPIs', pairs)

    ws2 = wb.create_sheet('Nati por día')
    serie = (payload.get('series') or {}).get('temporal') or []
    _style_header(ws2, ['Fecha', 'Enviados', 'Leídos', 'Recibidos'])
    for row_idx, row in enumerate(serie, 2):
        ws2.cell(row=row_idx, column=1, value=row.get('fecha', ''))
        ws2.cell(row=row_idx, column=2, value=row.get('enviados', 0))
        ws2.cell(row=row_idx, column=3, value=row.get('leidos', 0))
        ws2.cell(row=row_idx, column=4, value=row.get('recibidos', 0))

    semaforos = payload.get('semaforos') or {}
    labels = payload.get('semaforo_labels') or {}
    if semaforos:
        ws3 = wb.create_sheet('Semáforos Nati')
        _style_header(ws3, ['Métrica', 'Estado', 'Etiqueta'])
        metas = payload.get('metas') or {}
        for row_idx, (nombre, estado) in enumerate(semaforos.items(), 2):
            ws3.cell(row=row_idx, column=1, value=nombre)
            ws3.cell(row=row_idx, column=2, value=estado)
            ws3.cell(row=row_idx, column=3, value=labels.get(nombre, ''))
            if nombre in metas:
                ws3.cell(row=row_idx, column=4, value=f"Meta: {metas[nombre]}")


def _sheet_learning_empresa(wb, context):
    from core.analitica.metricas_empresa import calcular_metricas_empresa

    cid = context.get('cliente_filtro')
    curso_id = context.get('curso_filtro')
    grupo_id = context.get('grupo_filtro')
    modulo_hasta = context.get('modulo_hasta_filtro')
    payload = calcular_metricas_empresa(
        cliente_id=cid,
        curso_id=curso_id,
        grupo_id=grupo_id,
        desde=context.get('fecha_inicio') or None,
        hasta=context.get('fecha_fin') or None,
        modulo_hasta_numero=modulo_hasta,
        usar_drip_calendario=modulo_hasta is None,
    )

    ws = wb.active
    drip = payload.get('drip') or {}
    pairs = [
        ('Pestaña', 'learning / métricas empresa'),
        ('Denominador drip', drip.get('etiqueta_denominador', 'Drip hoy')),
        ('Módulos en base drip', drip.get('modulos_en_denominador', '—')),
    ]
    for k, v in (payload.get('resumen') or {}).items():
        pairs.append((k.replace('_', ' ').title(), v))
    for k, v in (payload.get('porcentajes') or {}).items():
        pairs.append((f'Pct {k}', v))
    metas = payload.get('metas') or {}
    for k, v in metas.items():
        pairs.append((f'Meta {k}', v))
    _write_kv_sheet(ws, 'Métricas empresa', pairs)

    ws_prog = wb.create_sheet('Progreso estudiantes')
    _style_header(ws_prog, [
        'Estudiante', 'Organización', 'Curso', 'Módulo actual', 'Módulos total',
        'Módulos drip', 'Estado', 'Avance total %', 'Avance drip (actual) %',
    ])
    for row_idx, row in enumerate(payload.get('progreso_estudiantes') or [], 2):
        ws_prog.cell(row=row_idx, column=1, value=row.get('nombre', ''))
        ws_prog.cell(row=row_idx, column=2, value=row.get('organizacion', ''))
        ws_prog.cell(row=row_idx, column=3, value=row.get('curso', ''))
        ws_prog.cell(row=row_idx, column=4, value=row.get('modulo_actual', ''))
        ws_prog.cell(row=row_idx, column=5, value=f"{row.get('modulos_completados', 0)}/{row.get('modulos_total', 0)}")
        ws_prog.cell(row=row_idx, column=6, value=f"{row.get('modulos_completados_drip', 0)}/{row.get('modulos_total_drip', 0)}")
        ws_prog.cell(row=row_idx, column=7, value=row.get('estado', ''))
        ws_prog.cell(row=row_idx, column=8, value=row.get('avance_pct', 0))
        ws_prog.cell(row=row_idx, column=9, value=row.get('avance_pct_drip', 0))

    distrib = (payload.get('series') or {}).get('distribucion_avance') or []
    if distrib:
        ws2 = wb.create_sheet('Distribución avance')
        _style_header(ws2, ['Estado', 'Cantidad'])
        for row_idx, row in enumerate(distrib, 2):
            ws2.cell(row=row_idx, column=1, value=row.get('label', row.get('estado', '')))
            ws2.cell(row=row_idx, column=2, value=row.get('total', row.get('cantidad', 0)))

    serie = (payload.get('series') or {}).get('temporal') or []
    ws3 = wb.create_sheet('Actividad diaria')
    _style_header(ws3, ['Fecha', 'Mensajes enviados', 'Avances'])
    for row_idx, row in enumerate(serie, 2):
        ws3.cell(row=row_idx, column=1, value=row.get('fecha', ''))
        ws3.cell(row=row_idx, column=2, value=row.get('mensajes_enviados', 0))
        ws3.cell(row=row_idx, column=3, value=row.get('avances', 0))

    ws4 = wb.create_sheet('Por organización')
    _style_header(ws4, ['Organización', 'Cursos', 'Estudiantes', 'Uso audio', 'Uso IA', 'Completados'])
    for row_idx, c in enumerate(context.get('clientes_detalle', []), 2):
        ws4.cell(row=row_idx, column=1, value=c['nombre'])
        ws4.cell(row=row_idx, column=2, value=c['cursos'])
        ws4.cell(row=row_idx, column=3, value=c['estudiantes'])
        ws4.cell(row=row_idx, column=4, value=c['uso_audio'])
        ws4.cell(row=row_idx, column=5, value=c['uso_ia'])
        ws4.cell(row=row_idx, column=6, value=c['cursos_completados'])


def _fmt_pct_cell(val):
    if val is None:
        return '—'
    return round(float(val), 1)


def _sheet_ops_portfolio(wb, ops_portfolio: dict):
    labels = ops_portfolio.get('labels') or {}
    ws = wb.active
    ws.title = 'Portfolio'
    headers = [
        'Organización',
        labels.get('activos_7d', 'Activos 7d'),
        labels.get('inicio_pct', 'Inicio %'),
        labels.get('culminacion_iniciados_pct', 'Culminación %'),
        labels.get('abandono_2s_pct', 'Abandono 2s %'),
        labels.get('nps', 'NPS'),
        'Señal',
        'Registrados',
    ]
    _style_header(ws, headers)
    for row_idx, f in enumerate(ops_portfolio.get('filas') or [], 2):
        ws.cell(row=row_idx, column=1, value=f.get('nombre') or '')
        ws.cell(row=row_idx, column=2, value=f.get('activos_7d') or 0)
        ws.cell(row=row_idx, column=3, value=_fmt_pct_cell(f.get('inicio_pct')))
        ws.cell(row=row_idx, column=4, value=_fmt_pct_cell(f.get('culminacion_iniciados_pct')))
        ws.cell(row=row_idx, column=5, value=_fmt_pct_cell(f.get('abandono_2s_pct')))
        nps = f.get('nps')
        ws.cell(row=row_idx, column=6, value='—' if nps is None else nps)
        ws.cell(row=row_idx, column=7, value=f.get('semaforo') or '')
        ws.cell(row=row_idx, column=8, value=f.get('registrados') or 0)
    meta = wb.create_sheet('Meta')
    _write_kv_sheet(meta, 'Meta', [
        ('Informe', 'Portfolio ops'),
        ('North Star', ops_portfolio.get('north_star') or ''),
        ('Organizaciones', ops_portfolio.get('n') or 0),
        ('Generado', datetime.now().strftime('%Y-%m-%d %H:%M')),
    ])


def _sheet_ops_glance(wb, ops_glance: dict):
    labels = ops_glance.get('labels') or {}
    kpis = ops_glance.get('kpis') or {}
    ws = wb.active
    _write_kv_sheet(ws, 'Glance KPIs', [
        ('Organización', ops_glance.get('org_nombre') or ''),
        ('Org ID', ops_glance.get('org_id') or ''),
        ('Semáforo', ops_glance.get('semaforo') or ''),
        (labels.get('activos_7d', 'Activos 7d') + ' (NS)', kpis.get('activos_7d')),
        (labels.get('inicio_pct', 'Inicio %'), _fmt_pct_cell(kpis.get('inicio_pct'))),
        (labels.get('culminacion_iniciados_pct', 'Culminación %'), _fmt_pct_cell(kpis.get('culminacion_iniciados_pct'))),
        (labels.get('abandono_2s_pct', 'Abandono 2s %'), _fmt_pct_cell(kpis.get('abandono_2s_pct'))),
        (labels.get('nps', 'NPS'), '—' if kpis.get('nps') is None else kpis.get('nps')),
        ('NPS n', kpis.get('nps_n') or 0),
        ('Registrados', kpis.get('registrados') or 0),
        ('En curso', kpis.get('en_curso') or 0),
        ('Certificados', kpis.get('certificados') or 0),
    ])
    serie = ops_glance.get('serie_chart') or {}
    ws_serie = wb.create_sheet('Activos por mes')
    _write_chart_series(
        ws_serie,
        'Activos por mes',
        serie.get('labels') or [],
        serie.get('values') or [],
        label_col='Mes',
        value_col='Activos',
    )


def export_dashboard_excel(
    *,
    context: dict,
    resumen_payload: dict,
    tab: str = 'executive',
    learning_section: str = 'reportes',
) -> HttpResponse:
    """Genera workbook multi-hoja según pestaña activa del dashboard."""
    wb = openpyxl.Workbook()

    if tab == 'executive':
        _sheet_executive(wb, context, resumen_payload)
    elif tab == 'ai_ops':
        _sheet_ai_ops(wb, context, resumen_payload)
    elif tab == 'commercial':
        _sheet_commercial(wb, context)
    elif tab == 'learning':
        if learning_section == 'metricas_empresa':
            _sheet_learning_empresa(wb, context)
        else:
            wb.active.title = 'Resumen'
            _write_kv_sheet(wb.active, 'Resumen', [('Pestaña', 'learning / reportes B2B')])
            _sheet_estudiantes(wb, context.get('estudiantes_detalle', []))
    elif tab == 'portfolio':
        glance = context.get('ops_glance')
        if glance:
            _sheet_ops_glance(wb, glance)
            tab_file = 'glance'
        else:
            _sheet_ops_portfolio(wb, context.get('ops_portfolio') or {})
            tab_file = 'portfolio'
        fecha_str = datetime.now().strftime('%Y%m%d_%H%M')
        filename = f'eki_ops_{tab_file}_{fecha_str}.xlsx'
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        response['Content-Disposition'] = f'attachment; filename={filename}'
        wb.save(response)
        return response
    else:
        _sheet_executive(wb, context, resumen_payload)
        _sheet_estudiantes(wb, context.get('estudiantes_detalle', []))

    fecha_str = datetime.now().strftime('%Y%m%d_%H%M')
    filename = f'eki_dashboard_{tab}_{fecha_str}.xlsx'
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename={filename}'
    wb.save(response)
    return response


def _pdf_table(data, col_widths=None):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#9A6CAC')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#d9d3e3')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f4fa')]),
    ]))
    return table


def export_dashboard_pdf(*, context: dict, tab: str = 'portfolio') -> HttpResponse:
    """PDF de Portfolio (ranking) o Glance (KPIs + serie). Solo tab portfolio."""
    from io import BytesIO

    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buffer = BytesIO()
    glance = context.get('ops_glance') if tab == 'portfolio' else None
    landscape_mode = not bool(glance)
    pagesize = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=1.2 * cm,
        rightMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
    )
    styles = getSampleStyleSheet()
    story = []
    fecha = datetime.now().strftime('%Y-%m-%d %H:%M')

    if glance:
        kpis = glance.get('kpis') or {}
        labels = glance.get('labels') or {}
        story.append(Paragraph(f"Glance ops — {glance.get('org_nombre') or ''}", styles['Title']))
        story.append(Paragraph(f'Generado {fecha} · Semáforo {glance.get("semaforo") or "—"}', styles['Normal']))
        story.append(Spacer(1, 0.4 * cm))
        rows = [
            ['Indicador', 'Valor'],
            [labels.get('activos_7d', 'Activos 7d') + ' (NS)', str(kpis.get('activos_7d') or 0)],
            [labels.get('inicio_pct', 'Inicio %'), str(_fmt_pct_cell(kpis.get('inicio_pct')))],
            [labels.get('culminacion_iniciados_pct', 'Culminación %'), str(_fmt_pct_cell(kpis.get('culminacion_iniciados_pct')))],
            [labels.get('abandono_2s_pct', 'Abandono 2s %'), str(_fmt_pct_cell(kpis.get('abandono_2s_pct')))],
            [labels.get('nps', 'NPS'), '—' if kpis.get('nps') is None else str(kpis.get('nps'))],
        ]
        story.append(_pdf_table(rows, col_widths=[10 * cm, 4 * cm]))
        serie = glance.get('serie_chart') or {}
        labels_s = serie.get('labels') or []
        values_s = serie.get('values') or []
        if labels_s:
            story.append(Spacer(1, 0.5 * cm))
            story.append(Paragraph('Activos por mes', styles['Heading2']))
            data = [['Mes', 'Activos']] + [[str(a), str(b)] for a, b in zip(labels_s, values_s)]
            story.append(_pdf_table(data, col_widths=[4 * cm, 4 * cm]))
        filename = f"eki_ops_glance_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    else:
        ops = context.get('ops_portfolio') or {}
        labels = ops.get('labels') or {}
        story.append(Paragraph('Portfolio ops — clientes', styles['Title']))
        story.append(Paragraph(
            f"Generado {fecha} · North Star: {ops.get('north_star') or 'Activos 7d'}",
            styles['Normal'],
        ))
        story.append(Spacer(1, 0.4 * cm))
        header = [
            'Organización',
            labels.get('activos_7d', 'Activos 7d'),
            labels.get('inicio_pct', 'Inicio %'),
            labels.get('culminacion_iniciados_pct', 'Culminación %'),
            labels.get('abandono_2s_pct', 'Abandono 2s %'),
            labels.get('nps', 'NPS'),
            'Señal',
        ]
        data = [header]
        for f in ops.get('filas') or []:
            nps = f.get('nps')
            data.append([
                str(f.get('nombre') or '')[:40],
                str(f.get('activos_7d') or 0),
                str(_fmt_pct_cell(f.get('inicio_pct'))),
                str(_fmt_pct_cell(f.get('culminacion_iniciados_pct'))),
                str(_fmt_pct_cell(f.get('abandono_2s_pct'))),
                '—' if nps is None else str(nps),
                str(f.get('semaforo') or ''),
            ])
        if len(data) == 1:
            data.append(['Sin organizaciones activas', '', '', '', '', '', ''])
        widths = [5.5 * cm, 2.2 * cm, 2.2 * cm, 2.5 * cm, 2.5 * cm, 1.8 * cm, 2 * cm]
        story.append(_pdf_table(data, col_widths=widths))
        filename = f"eki_ops_portfolio_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename={filename}'
    return response
