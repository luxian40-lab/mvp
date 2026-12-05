"""Snapshot sin caché del panel Inicio (/admin/)."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.db.models import Count, Q
from django.utils import timezone

from core.admin_vistas.snapshot_panel_acciones import _panel_snapshot_acciones
from core.admin_vistas.snapshot_panel_cierre import _panel_snapshot_armar_respuesta
from core.admin_vistas.snapshot_panel_cobertura import _panel_snapshot_cobertura_y_actividad
from core.models import Campana, Cliente, Curso, Estudiante

logger = logging.getLogger(__name__)


def _build_panel_snapshot_uncached() -> dict[str, Any]:
    """KPIs y bloques del Panel (Inicio) con datos reales."""
    from core.admin_vistas.views_admin_panel import (
        _avg_avance_pct,
        _gasto_llm_panel,
        _pct_delta,
        _relativo,
    )

    now = timezone.now()
    hoy = timezone.localdate()
    ayer = hoy - timedelta(days=1)
    hace_7 = now - timedelta(days=7)

    est_activos = Estudiante.objects.filter(activo=True).count()
    est_ayer = Estudiante.objects.filter(activo=True, fecha_registro__date__lte=ayer).count()
    activos_7d = (
        Estudiante.objects.filter(activo=True)
        .filter(
            Q(progresos__fecha_ultimo_avance__gte=hace_7)
            | Q(
                mensajes_whatsapp__tipo='INCOMING',
                mensajes_whatsapp__fecha__gte=hace_7,
            )
        )
        .distinct()
        .count()
    )

    try:
        from core.certificados.models_certificados import Certificado

        certs = Certificado.objects.filter(emitido=True).count()
        certs_ayer = Certificado.objects.filter(
            emitido=True, fecha_emision__date__lte=ayer
        ).count()
        certs_7d = Certificado.objects.filter(
            emitido=True, fecha_emision__gte=hace_7
        ).count()
    except Exception:
        logger.exception('panel_snapshot_certificados_kpi_fail')
        certs = 0
        certs_ayer = 0
        certs_7d = 0

    campanas_enviadas = Campana.objects.filter(ejecutada=True).count()
    campanas_7d = 0
    try:
        from core.domains.analytics.metricas import q_enviolog_ok
        from core.models import EnvioLog

        campanas_7d = (
            EnvioLog.objects.filter(fecha_envio__gte=hace_7)
            .filter(q_enviolog_ok())
            .values('campana_id')
            .distinct()
            .count()
        )
    except Exception:
        logger.exception('panel_snapshot_campanas_7d_enviolog_fail')
        campanas_7d = Campana.objects.filter(
            ejecutada=True
        ).filter(
            Q(fecha_programada__gte=hace_7)
            | Q(fecha_programada__isnull=True, fecha_creacion__gte=hace_7)
        ).count()
    avance = _avg_avance_pct()
    empresas = Cliente.objects.filter(activo=True).count()
    empresas_ayer = Cliente.objects.filter(
        activo=True, fecha_registro__date__lte=ayer
    ).count()

    mapa, cobertura, depts_con_estudiantes, actividad = _panel_snapshot_cobertura_y_actividad(
        est_activos=est_activos,
        relativo_fn=_relativo,
    )

    insights = []
    cursos_activos = Curso.objects.filter(activo=True).count()
    sin_progreso = (
        Estudiante.objects.filter(activo=True)
        .annotate(np=Count('progresos'))
        .filter(np=0)
        .count()
    )
    if sin_progreso >= 5:
        insights.append(
            {
                'nivel': 'warn',
                'texto': f'{sin_progreso} estudiantes activos sin progreso de curso.',
                'cta': 'Ver estudiantes',
                'url': '/admin/core/estudiante/?eki_progreso=sin',
            }
        )
    if depts_con_estudiantes or mapa.get('con_municipio_mapeado'):
        insights.append(
            {
                'nivel': 'info',
                'texto': (
                    f'Mapa live: {mapa.get("con_municipio_mapeado", 0)} estudiantes '
                    f'en mapa · {mapa.get("municipios_distintos", 0)} municipios · '
                    f'{depts_con_estudiantes} departamentos.'
                ),
                'cta': 'Ampliar cobertura',
                'url': '/admin/cobertura/',
            }
        )
    else:
        insights.append(
            {
                'nivel': 'warn',
                'texto': (
                    'Pocos estudiantes con municipio/departamento DANE. '
                    'Sin geo el mapa queda vacío aunque haya activos.'
                ),
                'cta': 'Ver estudiantes',
                'url': '/admin/core/estudiante/',
            }
        )
    if cursos_activos:
        insights.append(
            {
                'nivel': 'ok',
                'texto': f'{cursos_activos} cursos activos en catálogo.',
                'cta': 'Ver cursos',
                'url': '/admin/core/curso/',
            }
        )

    espacios = [
        {
            'key': 'portal',
            'nombre': 'Portal',
            'desc': 'Coordinadores B2B y programas',
            'metrics': [
                {'label': 'Orgs', 'value': empresas},
                {'label': 'Estudiantes', 'value': est_activos},
                {'label': 'Activos 7d', 'value': activos_7d},
            ],
            'url': 'https://app.eki.technology/portal/',
            'tone': 'blue',
            'external': True,
        },
        {
            'key': 'exito',
            'nombre': 'Centro de Éxito',
            'desc': 'Riesgo, retención e intervenciones',
            'metrics': [
                {'label': 'Sin progreso', 'value': sin_progreso},
                {'label': 'Depts', 'value': depts_con_estudiantes},
                {'label': 'Certs', 'value': certs},
            ],
            'url': '/admin/dashboard/?tab=retencion',
            'tone': 'gold',
            'external': False,
        },
    ]

    acciones = _panel_snapshot_acciones(
        hoy=hoy,
        hace_7=hace_7,
        sin_progreso=sin_progreso,
        insights=insights,
    )

    return _panel_snapshot_armar_respuesta(
        now=now,
        est_activos=est_activos,
        est_ayer=est_ayer,
        activos_7d=activos_7d,
        certs=certs,
        certs_ayer=certs_ayer,
        certs_7d=certs_7d,
        campanas_enviadas=campanas_enviadas,
        campanas_7d=campanas_7d,
        avance=avance,
        empresas=empresas,
        empresas_ayer=empresas_ayer,
        sin_progreso=sin_progreso,
        cursos_activos=cursos_activos,
        mapa=mapa,
        cobertura=cobertura,
        depts_con_estudiantes=depts_con_estudiantes,
        actividad=actividad,
        insights=insights,
        espacios=espacios,
        acciones=acciones,
        pct_delta_fn=_pct_delta,
        gasto_llm_fn=_gasto_llm_panel,
    )