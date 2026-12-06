"""Contrato usable de emisión a EventOutbox (Arco A).

Envuelve `publicar_evento` con territory_id vía DIVIPOLA e idempotencia opcional.
No abre Event Engine nuevo ni Data Lake.
"""
from __future__ import annotations

import uuid
from typing import Any

from core.agentes.event_engine import publicar_evento
from core.territorio.divipola import resolver_territory_id

# Namespace fijo para uuid5 de idempotencia (no es secreto).
_IDEMPOTENCY_NS = uuid.UUID('a3c0e710-2026-4a01-9b11-0f1c0e1e0b01')


def emitir_hecho_outbox(
    *,
    event_type: str,
    payload: dict[str, Any] | None = None,
    org_id: int | None = None,
    territory_id: str = '',
    municipio: str = '',
    departamento: str = '',
    actor_tipo: str = 'system',
    actor_id: str | int | None = None,
    occurred_at=None,
    pii_class: str = 'internal',
    correlation_ids: list | None = None,
    session_or_trace_id: str = '',
    idempotency_key: str = '',
) -> Any:
    """
    Emite un hecho a EventOutbox.

    - Rellena `territory_id` desde municipio/depto si falta.
    - Si `idempotency_key` no es vacío, reutiliza la fila con el mismo event_id (uuid5).
    """
    from core.models import EventOutbox

    tipo = (event_type or '').strip()
    if not tipo:
        raise ValueError('event_type requerido')

    tid = (territory_id or '').strip()
    if not tid and (municipio or '').strip():
        tid = resolver_territory_id(municipio, departamento)

    event_id = None
    if (idempotency_key or '').strip():
        event_id = uuid.uuid5(_IDEMPOTENCY_NS, f'{tipo}:{(idempotency_key or "").strip()}')
        existente = EventOutbox.objects.filter(event_id=event_id).first()
        if existente is not None:
            return existente

    return publicar_evento(
        event_type=tipo,
        payload=payload,
        org_id=org_id,
        territory_id=tid,
        municipio=municipio,
        departamento=departamento,
        actor_tipo=actor_tipo,
        actor_id=actor_id,
        occurred_at=occurred_at,
        pii_class=pii_class or 'internal',
        correlation_ids=correlation_ids,
        session_or_trace_id=session_or_trace_id,
        event_id=event_id,
    )
