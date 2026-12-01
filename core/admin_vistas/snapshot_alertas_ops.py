"""Tarjetas de alerta operativa para el snapshot del panel Inicio (/admin/)."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _build_alertas_ops(
    *,
    now,
    wa_fallos_24h: int,
    n_63019: int,
    n_63021: int,
    meta_fallos_24h: dict | None = None,
) -> list[dict[str, Any]]:
    """Tarjetas de alerta operativa para Inicio (Meta por código, Twilio, media, infra)."""
    alertas: list[dict[str, Any]] = []
    meta_fallos_24h = meta_fallos_24h or {}
    if meta_fallos_24h:
        detalle = ', '.join(f'{n}×{code}' for code, n in sorted(meta_fallos_24h.items()))
        alertas.append({
            'nivel': 'fail',
            'titulo': f'Fallos Meta 24h: {detalle}',
            'texto': 'Códigos de Cloud API en la línea Meta. 63019 y 63021 quedan solo en Twilio.',
            'cta': 'Ver historial WA',
            'url': '/admin/core/whatsapplog/?canal__exact=meta',
            'icon': 'error',
        })

    try:
        from core.canal.meta_token import token_invalido

        if token_invalido():
            alertas.append({
                'nivel': 'fail',
                'titulo': 'Token de Meta inválido',
                'texto': 'Graph devolvió 190. Las campañas y el reenganche no envían hasta que rote el token.',
                'cta': 'Infra',
                'url': '/admin/infra/',
                'icon': 'error',
            })
    except Exception:
        logger.exception('snapshot_alertas_token_meta_fail')

    if wa_fallos_24h >= 1:
        detalle = []
        if n_63019:
            detalle.append(f'{n_63019}×63019')
        if n_63021:
            detalle.append(f'{n_63021}×63021')
        extra = f' ({", ".join(detalle)})' if detalle else ''
        alertas.append(
            {
                'nivel': 'fail' if (n_63019 or n_63021) else 'warn',
                'titulo': f'WhatsApp fallidos 24h: {wa_fallos_24h}{extra}',
                'texto': 'Twilio: descarga media (63019) o codec video (63021).',
                'cta': 'Ver historial Twilio',
                'url': '/admin/core/whatsapplog/?canal__exact=twilio',
                'icon': 'error',
            }
        )

    try:
        from core.curso.media_wa_audit import contar_media_en_riesgo

        media = contar_media_en_riesgo(solo_activos=True)
        total = int(media.get('total') or 0)
        if total >= 1:
            n_fail = int(media.get('fail') or 0)
            n_warn = int(media.get('warn') or 0)
            top = media.get('top_cursos') or []
            nombres = ', '.join(
                (t.get('curso_nombre') or '')[:28] for t in top[:3]
            )
            if nombres and len(top) > 3:
                nombres += '…'
            alertas.append(
                {
                    'nivel': 'fail' if n_fail else 'warn',
                    'titulo': f'Media en riesgo: {total} paso(s)',
                    'texto': (
                        f'No apto: {n_fail} · sin verificar: {n_warn}.'
                        + (f' Cursos: {nombres}.' if nombres else '')
                    ),
                    'cta': 'Module Builder',
                    'url': (
                        f'/admin/module-builder/{top[0]["modulo_id"]}/'
                        if top
                        else '/admin/core/curso/'
                    ),
                    'icon': 'videocam_off',
                }
            )
    except Exception:
        logger.exception('snapshot_alertas_media_riesgo_fail')

    try:
        from core.analitica.infra_monitor import header_health_strip

        strip = header_health_strip(force=False)
        bad = [s for s in strip if (s.get('tone') or '') in ('warn', 'fail', 'red', 'yellow')]
        if bad:
            alertas.append(
                {
                    'nivel': 'warn',
                    'titulo': f'Infra: {len(bad)} señal(es)',
                    'texto': ' · '.join((b.get('label') or b.get('title') or '—')[:40] for b in bad[:3]),
                    'cta': 'Monitor infra',
                    'url': '/admin/infra/',
                    'icon': 'monitor_heart',
                }
            )
    except Exception:
        logger.exception('snapshot_alertas_infra_fail')

    if not alertas:
        alertas.append(
            {
                'nivel': 'ok',
                'titulo': 'Sin alertas críticas',
                'texto': 'WA 24h, media publicada e infra en verde según umbrales actuales.',
                'cta': 'Dashboard ops',
                'url': '/admin/dashboard/',
                'icon': 'check_circle',
            }
        )

    return alertas