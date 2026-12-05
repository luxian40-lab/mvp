"""Armado final del dict del snapshot Inicio (KPIs, cola, WA 24h)."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Callable

from django.db.models import Q
from django.utils import timezone

from core.analitica.infra_monitor import header_health_strip
from core.admin_vistas.snapshot_alertas_ops import _build_alertas_ops
from core.admin_vistas.snapshot_ecosistema import _build_ecosistema

logger = logging.getLogger(__name__)


def _panel_snapshot_armar_respuesta(
    *,
    now,
    est_activos: int,
    est_ayer: int,
    activos_7d: int,
    certs: int,
    certs_ayer: int,
    certs_7d: int,
    campanas_enviadas: int,
    campanas_7d: int,
    avance: float,
    empresas: int,
    empresas_ayer: int,
    sin_progreso: int,
    cursos_activos: int,
    mapa: dict,
    cobertura: list,
    depts_con_estudiantes: int,
    actividad: list,
    insights: list,
    espacios: list,
    acciones: list,
    pct_delta_fn: Callable,
    gasto_llm_fn: Callable,
) -> dict[str, Any]:
    atajos: list = []

    eventos_ia_total = 0
    try:
        from core.models import EventoIA

        eventos_ia_total = EventoIA.objects.count()
    except Exception:
        logger.exception('snapshot_panel_eventos_ia_total_fail')

    wa_24h = 0
    wa_fallos_24h = 0
    n_63021 = 0
    n_63019 = 0
    meta_fallos_24h: dict = {}
    prospectos = 0
    twilio_txt = ''
    try:
        from core.models import WhatsappLog

        desde_24 = now - timedelta(hours=24)
        logs = WhatsappLog.objects.filter(tipo='SENT', fecha__gte=desde_24)
        wa_24h = logs.count()
        twilio = logs.filter(canal='twilio')
        fallos = twilio.filter(
            Q(estado__iexact='undelivered')
            | Q(estado__iexact='failed')
            | Q(error_detalle__icontains='63021')
            | Q(error_detalle__icontains='63019')
        )
        wa_fallos_24h = fallos.count()
        n_63021 = fallos.filter(error_detalle__icontains='63021').count()
        n_63019 = fallos.filter(error_detalle__icontains='63019').count()
        from core.canal.meta_estados import contar_fallos_meta_24h

        meta_fallos_24h = contar_fallos_meta_24h(desde_24)
    except Exception:
        logger.exception('snapshot_panel_wa_stats_24h_fail')
    try:
        from core.models import ProspectoB2B

        prospectos = ProspectoB2B.objects.count()
    except Exception:
        logger.exception('snapshot_panel_prospectos_fail')
    try:
        from core.canal.twilio_balance import twilio_balance_badge

        twilio_txt, _tono = twilio_balance_badge()
    except Exception:
        logger.exception('snapshot_panel_twilio_balance_fail')
        twilio_txt = ''

    alertas = _build_alertas_ops(
        now=now,
        wa_fallos_24h=wa_fallos_24h,
        n_63019=n_63019,
        n_63021=n_63021,
        meta_fallos_24h=meta_fallos_24h,
    )

    ecosistema = _build_ecosistema(
        cursos_activos=cursos_activos,
        est_activos=est_activos,
        activos_7d=activos_7d,
        empresas=empresas,
        campanas_enviadas=campanas_enviadas,
        campanas_7d=campanas_7d,
        certs=certs,
        avance=float(avance or 0),
        eventos_ia=len(actividad),
        eventos_ia_total=eventos_ia_total,
        sin_progreso=sin_progreso,
        wa_24h=wa_24h,
        wa_fallos_24h=wa_fallos_24h,
        n_63021=n_63021,
        prospectos=prospectos,
        munis=int(mapa.get('municipios_distintos') or 0),
        twilio_txt=twilio_txt,
    )

    def _kpi(label, value, *, delta=None, note=None, tone='purple'):
        item = {
            'label': label,
            'value': value,
            'delta': delta,
            'note': note,
            'tone': tone,
        }
        if delta is None:
            item['delta_dir'] = 'flat'
        elif delta > 0:
            item['delta_dir'] = 'up'
        elif delta < 0:
            item['delta_dir'] = 'down'
        else:
            item['delta_dir'] = 'flat'
        return item

    meta_n = 0
    if isinstance(meta_fallos_24h, dict):
        meta_n = sum(int(v or 0) for v in meta_fallos_24h.values())
    cola: list[dict[str, Any]] = []
    try:
        from core.campanas.models_campana_meta import CampanaMeta

        for camp in (
            CampanaMeta.objects.filter(ejecutada=False, plantilla__estado='APPROVED')
            .select_related('plantilla')
            .order_by('-id')[:3]
        ):
            cola.append({
                'titulo': camp.nombre,
                'detalle': 'Plantilla aprobada, lista para enviar',
                'url': f'/admin/core/campanameta/{camp.pk}/change/',
                'cta': 'Abrir',
            })
    except Exception:
        logger.exception('snapshot_panel_cola_campana_meta_fail')
    for acc in acciones:
        if len(cola) >= 5 or not acc.get('destacada'):
            continue
        cola.append({
            'titulo': acc.get('label') or 'Revisar',
            'detalle': 'Para revisar hoy',
            'url': acc.get('url') or '/admin/core/estudiante/',
            'cta': 'Abrir',
        })

    return {
        'inicio_cifras': [
            {
                'label': 'Activos',
                'value': est_activos,
                'url': '/admin/core/estudiante/',
            },
            {
                'label': 'Sin progreso',
                'value': sin_progreso,
                'url': '/admin/core/estudiante/?eki_progreso=sin',
            },
            {
                'label': 'Fallos 24 h',
                'value': wa_fallos_24h + meta_n,
                'url': '/admin/core/whatsapplog/?codigo_twilio=fallos',
            },
        ],
        'cola': cola[:5],
        'kpis': [
            _kpi(
                'Estudiantes activos',
                est_activos,
                delta=pct_delta_fn(est_activos, est_ayer),
                note=f'{activos_7d} activos 7d',
                tone='purple',
            ),
            _kpi(
                'Certificados',
                certs,
                delta=pct_delta_fn(certs, certs_ayer),
                note=f'{certs_7d} en 7d' if certs_7d else None,
                tone='green',
            ),
            _kpi(
                'Campañas',
                campanas_enviadas,
                delta=None,
                note=f'{campanas_7d} en 7d' if campanas_7d else 'Sin envíos 7d',
                tone='blue',
            ),
            _kpi(
                'Avance medio',
                f'{int(round(float(avance or 0)))}%',
                delta=None,
                note='Solo módulos publicados WA',
                tone='purple',
            ),
            _kpi(
                'Empresas',
                empresas,
                delta=(
                    pct_delta_fn(empresas, empresas_ayer)
                    if empresas != empresas_ayer
                    else None
                ),
                note=None,
                tone='gold',
            ),
        ],
        'cobertura': cobertura,
        'mapa': mapa,
        'activos_7d': activos_7d,
        'depts_activos': depts_con_estudiantes,
        'depts_meta': 32,
        'actividad': actividad,
        'insights': insights,
        'alertas': alertas,
        'espacios': espacios,
        'acciones': acciones,
        'atajos': atajos,
        'ecosistema': ecosistema,
        'health': header_health_strip(force=False),
        'actualizado': timezone.localtime(now).strftime('%H:%M'),
        'gasto_llm': gasto_llm_fn(),
    }