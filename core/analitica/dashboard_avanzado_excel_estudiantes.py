"""Hoja Estudiantes del export Excel de métricas admin."""
from django.db.models import Max

from core.analitica.dashboard_avanzado_excel_util import _excel_safe
from core.curso.module_steps import pasos_activos_qs


def _avance_drip_pct(progreso) -> int:
    if not progreso:
        return 0
    from core.curso.drip_schedule import avance_sobre_modulos, modulos_para_metricas

    mods = modulos_para_metricas(progreso.estudiante, progreso.curso)
    _, _, pct = avance_sobre_modulos(progreso, mods)
    return pct


def _excel_metricas_paso_actual(prog):
    """Sección / orden / vista de texto del micro al que apunta el progreso (incl. evaluación pendiente)."""
    if not prog or not getattr(prog, 'modulo_actual_id', None):
        return '', '', ''
    mod = prog.modulo_actual
    try:
        qs = list(pasos_activos_qs(mod))
    except Exception:
        return '', '', ''
    if getattr(prog, 'esperando_respuesta_evaluacion_paso', False) and getattr(
        prog, 'paso_evaluacion_paso_id', None
    ):
        paso = getattr(prog, 'paso_evaluacion_paso', None)
        if paso and paso.modulo_id == mod.id:
            seccion = paso.seccion
            lbl = ''
            if seccion:
                lbl = f"#{seccion.orden}"
                if (seccion.titulo or '').strip():
                    lbl = f"{lbl} {(seccion.titulo or '').strip()[:50]}"
            snip = (paso.contenido or '')[:100].replace('\n', ' ')
            return lbl.strip(), str(paso.orden), snip
    idx = getattr(prog, 'paso_actual_modulo', None) or 0
    if not (1 <= idx <= len(qs)):
        return '', '', ''
    paso = qs[idx - 1]
    seccion = paso.seccion
    lbl = ''
    if seccion:
        lbl = f"#{seccion.orden}"
        if (seccion.titulo or '').strip():
            lbl = f"{lbl} {(seccion.titulo or '').strip()[:50]}"
    snip = (paso.contenido or '')[:100].replace('\n', ' ')
    return lbl.strip(), str(paso.orden), snip


def rellenar_hoja_estudiantes_metricas(wb, *, estudiantes_q, whatsapp_q, progresos_q):
    ws_est = wb.create_sheet("Estudiantes")
    ws_est.append(
        [
            "Nombre",
            "Cédula",
            "Teléfono",
            "Cliente",
            "Estado",
            "Último mensaje",
            "Curso actual",
            "Módulo actual",
            "Paso siguiente (*listo*)",
            "Sección (interno)",
            "Orden micro",
            "Contenido paso (vista)",
            "Eval. paso pendiente",
            "% Progreso total",
            "% Avance drip (actual)",
            "Fecha inscripción",
        ]
    )
    ultimo_msg_por_tel = {
        row['telefono']: row['ultima']
        for row in whatsapp_q.values('telefono').annotate(ultima=Max('fecha'))
    }
    progresos_lista = list(progresos_q.order_by('-fecha_ultimo_avance'))
    progreso_por_est = {p.estudiante_id: p for p in progresos_lista}
    from core.analitica.avance_progreso import mapa_porcentaje_avance

    avance_map = mapa_porcentaje_avance(p.id for p in progresos_lista)
    for est in estudiantes_q:
        prog = progreso_por_est.get(est.id)
        paso_wa = ''
        eval_pend = ''
        sec_lbl = ''
        ord_micro = ''
        snip_paso = ''
        if prog:
            if getattr(prog, 'esperando_respuesta_evaluacion_paso', False):
                eval_pend = 'Sí'
            else:
                paso_wa = str(getattr(prog, 'paso_actual_modulo', '') or '')
            sec_lbl, ord_micro, snip_paso = _excel_metricas_paso_actual(prog)
        ws_est.append([
            est.nombre,
            est.cedula,
            est.telefono,
            est.cliente.nombre if est.cliente_id else '',
            est.estado_chat,
            _excel_safe(ultimo_msg_por_tel.get(est.telefono)),
            prog.curso.nombre if prog else '',
            f"M{prog.modulo_actual.numero}" if prog and prog.modulo_actual_id else '',
            paso_wa,
            sec_lbl,
            ord_micro,
            snip_paso,
            eval_pend,
            avance_map.get(prog.id, 0) if prog else 0,
            _avance_drip_pct(prog) if prog else 0,
            _excel_safe(est.fecha_registro),
        ])