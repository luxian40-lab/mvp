"""Acciones destacadas del snapshot Inicio (/admin/)."""
from __future__ import annotations

import logging
from typing import Any

from core.models import Campana, Curso

logger = logging.getLogger(__name__)


def _panel_snapshot_acciones(
    *,
    hoy,
    hace_7,
    sin_progreso: int,
    insights: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """CTAs operativos (envíos fallidos, campañas hoy, borradores, etc.)."""
    acciones: list[dict[str, Any]] = []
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
    return acciones