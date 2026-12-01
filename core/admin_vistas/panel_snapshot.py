"""Snapshot sin caché del panel Inicio (/admin/)."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.db.models import Count, Q
from django.utils import timezone

from core.analitica.infra_monitor import header_health_strip
from core.models import Campana, Cliente, Curso, Estudiante
from core.admin_vistas.snapshot_alertas_ops import _build_alertas_ops
from core.admin_vistas.snapshot_ecosistema import _build_ecosistema
from core.admin_vistas.views_cobertura_admin import get_cobertura_global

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

    # Misma fuente que el mapa Leaflet (cache 45s)
    mapa = {
        'total_estudiantes': est_activos,
        'departamentos_distintos': 0,
        'municipios_distintos': 0,
        'con_municipio_mapeado': 0,
        'generated_at': '',
    }
    cobertura = []
    depts_con_estudiantes = 0
    try:
        geo = get_cobertura_global(force=False)
        mapa = {
            'total_estudiantes': geo.get('total_estudiantes') or est_activos,
            'departamentos_distintos': geo.get('departamentos_distintos') or 0,
            'municipios_distintos': geo.get('municipios_distintos') or 0,
            'con_municipio_mapeado': geo.get('con_municipio_mapeado') or 0,
            'generated_at': geo.get('generated_at') or '',
        }
        top = geo.get('por_departamento') or []
        max_n = top[0]['cantidad'] if top else 1
        cobertura = [
            {
                'nombre': d['departamento'],
                'n': d['cantidad'],
                'pct': int(round(d['cantidad'] / max_n * 100)) if max_n else 0,
            }
            for d in top[:8]
        ]
        depts_con_estudiantes = mapa['departamentos_distintos']
    except Exception:
        dept_rows = list(
            Estudiante.objects.filter(activo=True)
            .exclude(departamento__isnull=True)
            .exclude(departamento='')
            .values('departamento')
            .annotate(n=Count('id'))
            .order_by('-n')[:8]
        )
        max_dept = max((d['n'] for d in dept_rows), default=1)
        cobertura = [
            {
                'nombre': d['departamento'],
                'n': d['n'],
                'pct': int(round(d['n'] / max_dept * 100)),
            }
            for d in dept_rows
        ]
        depts_con_estudiantes = len(dept_rows)
    actividad = []
    try:
        from core.models import EventoIA

        for ev in EventoIA.objects.order_by('-created_at')[:6]:
            actividad.append(
                {
                    'texto': (ev.tipo or 'evento').replace('_', ' '),
                    'cuando': ev.created_at,
                    'relativo': _relativo(ev.created_at),
                }
            )
    except Exception:
        logger.exception('snapshot_panel_actividad_evento_ia_fail')
    if not actividad:
        try:
            from core.models import EstudianteEventoAprendizaje

            for ev in EstudianteEventoAprendizaje.objects.select_related('estudiante').order_by(
                '-created_at'
            )[:6]:
                nombre = ''
                if ev.estudiante_id:
                    nombre = (ev.estudiante.nombre or '')[:40]
                actividad.append(
                    {
                        'texto': f"{ev.tipo.replace('_', ' ')}"
                        + (f' · {nombre}' if nombre else ''),
                        'cuando': ev.created_at,
                        'relativo': _relativo(ev.created_at),
                    }
                )
        except Exception:
            logger.exception('snapshot_panel_actividad_evento_aprendizaje_fail')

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

    acciones = []
    try:
        from core.models import EnvioLog

        from core.domains.analytics.metricas import q_enviolog_fail

        n_fallos = EnvioLog.objects.filter(
            q_enviolog_fail(),
            fecha_envio__gte=hace_7,
        ).count()
        if n_fallos >= 1:
            acciones.append(
                {
                    'label': f'Envíos fallidos ({n_fallos})',
                    'url': '/admin/core/enviolog/?estado__exact=FALLIDO',
                    'icon': 'error',
                    'destacada': True,
                }
            )
    except Exception:
        logger.exception('snapshot_panel_acciones_enviolog_fail')

    campanas_hoy = Campana.objects.filter(
        ejecutada=False,
        fecha_programada__date=hoy,
    ).count()
    if campanas_hoy:
        acciones.append(
            {
                'label': f'Campañas hoy ({campanas_hoy})',
                'url': '/admin/core/campana/',
                'icon': 'schedule',
                'destacada': True,
            }
        )

    if sin_progreso >= 5:
        acciones.append(
            {
                'label': f'Sin progreso ({sin_progreso})',
                'url': '/admin/core/estudiante/?eki_progreso=sin',
                'icon': 'person_off',
                'destacada': True,
            }
        )

    try:
        from core.certificados.models_certificados import Certificado

        certs_pend_wa = Certificado.objects.filter(
            emitido=True,
            enviado_whatsapp=False,
        ).count()
        if certs_pend_wa >= 1:
            acciones.insert(
                0,
                {
                    'label': f'Certs pend. WA ({certs_pend_wa})',
                    'url': '/admin/envio-certificados/',
                    'icon': 'workspace_premium',
                    'destacada': True,
                },
            )
            insights.insert(
                0,
                {
                    'nivel': 'warn',
                    'texto': (
                        f'{certs_pend_wa} certificado(s) emitido(s) '
                        'sin envío por WhatsApp.'
                    ),
                    'cta': 'Envío certificados',
                    'url': '/admin/envio-certificados/',
                },
            )
    except Exception:
        logger.exception('snapshot_panel_acciones_cert_pend_wa_fail')

    try:
        from core.models import Modulo

        n_mod_borrador = Modulo.objects.filter(
            publicado_wa=False,
            curso__activo=True,
        ).exclude(curso__modo_aula=Curso.MODO_AULA_CLASES).count()
        if n_mod_borrador >= 1:
            acciones.insert(
                0,
                {
                    'label': f'Módulos borrador ({n_mod_borrador})',
                    'url': '/admin/core/modulo/?publicado_wa__exact=0',
                    'icon': 'visibility_off',
                    'destacada': True,
                },
            )
            insights.insert(
                0,
                {
                    'nivel': 'warn',
                    'texto': (
                        f'{n_mod_borrador} módulo(s) en borrador: '
                        'el campo no los envía hasta Publicar.'
                    ),
                    'cta': 'Ver borradores',
                    'url': '/admin/core/modulo/?publicado_wa__exact=0',
                },
            )
    except Exception:
        logger.exception('snapshot_panel_acciones_modulo_borrador_fail')

    try:
        from core.curso.modulo_publicacion import campanas_programadas_con_borradores

        for item in campanas_programadas_con_borradores()[:5]:
            fp = item['fecha_programada']
            when = fp.strftime('%d/%m %H:%M') if fp else '—'
            acciones.insert(
                0,
                {
                    'label': f'Campaña · {item["n_borradores"]} borrador(es)',
                    'url': f'/admin/core/campana/{item["campana_id"]}/change/',
                    'icon': 'event_busy',
                    'destacada': True,
                },
            )
            insights.insert(
                0,
                {
                    'nivel': 'warn',
                    'texto': (
                        f'«{item["campana_nombre"]}» programada {when} '
                        f'con {item["n_borradores"]} módulo(s) borrador en '
                        f'«{item["curso_nombre"]}».'
                    ),
                    'cta': 'Revisar campaña',
                    'url': f'/admin/core/campana/{item["campana_id"]}/change/',
                },
            )
    except Exception:
        logger.exception('snapshot_panel_acciones_campanas_borradores_fail')

    acciones.extend([
        {'label': 'Nuevo curso', 'url': '/admin/core/curso/add/', 'icon': 'school'},
        {'label': 'Nueva campaña', 'url': '/admin/core/campana/add/', 'icon': 'campaign'},
        {'label': 'Nueva empresa', 'url': '/admin/core/cliente/add/', 'icon': 'apartment'},
        {'label': 'Certificados', 'url': '/admin/envio-certificados/', 'icon': 'verified'},
        {'label': 'Estudiantes', 'url': '/admin/core/estudiante/', 'icon': 'group'},
        {'label': 'Conversaciones', 'url': '/admin/conversaciones/', 'icon': 'chat'},
        {'label': 'Dashboard', 'url': '/admin/dashboard/', 'icon': 'dashboard'},
        {'label': 'Infra', 'url': '/admin/infra/', 'icon': 'monitor_heart'},
    ])
    # Atajos fusionados en acciones (una sola fila de CTAs).
    atajos = []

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
    meta_fallos_24h = {}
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
    cola = []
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
                delta=_pct_delta(est_activos, est_ayer),
                note=f'{activos_7d} activos 7d',
                tone='purple',
            ),
            _kpi(
                'Certificados',
                certs,
                delta=_pct_delta(certs, certs_ayer),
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
                    _pct_delta(empresas, empresas_ayer)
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
        'gasto_llm': _gasto_llm_panel(),
    }
