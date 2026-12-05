"""Agregados Meta webhook para el inicio (bloque de _armar)."""
from __future__ import annotations

from django.db.models import Count, Q
from django.utils import timezone


def metricas_webhook_inicio(*, puede_wh: bool, hace_24, hace_5) -> tuple[int, int, int, list[dict]]:
    """errores_24, sin_respuesta, sin_respuesta_24, errores_recientes."""
    if not puede_wh:
        return 0, 0, 0, []
    from core.canal.models_meta_webhook import MetaWebhookEvento

    agg = MetaWebhookEvento.objects.aggregate(
        errores_24=Count(
            'id',
            filter=Q(resultado='error', recibido_en__gte=hace_24),
        ),
        sin_respuesta=Count(
            'id',
            filter=Q(resultado='recibido', recibido_en__lte=hace_5),
        ),
        sin_respuesta_24=Count(
            'id',
            filter=Q(
                resultado='recibido',
                recibido_en__lte=hace_5,
                recibido_en__gte=hace_24,
            ),
        ),
    )
    errores_24 = int(agg['errores_24'] or 0)
    sin_respuesta = int(agg['sin_respuesta'] or 0)
    sin_respuesta_24 = int(agg['sin_respuesta_24'] or 0)
    errores = _errores_recientes()
    return errores_24, sin_respuesta, sin_respuesta_24, errores


def _errores_recientes() -> list[dict]:
    from core.canal.models_meta_webhook import MetaWebhookEvento

    filas = []
    for ev in MetaWebhookEvento.objects.filter(resultado='error').order_by('-recibido_en')[:5]:
        cuando = timezone.localtime(ev.recibido_en) if ev.recibido_en else None
        telefono = ev.telefono or ''
        sufijo = telefono[-4:] if telefono else '—'
        que = (ev.error or ev.tipo or 'Error de webhook').strip()
        filas.append({
            'hora': cuando.strftime('%H:%M') if cuando else '—',
            'que': que[:80],
            'sufijo': sufijo,
            'linea': 'Sin dato',
        })
    return filas