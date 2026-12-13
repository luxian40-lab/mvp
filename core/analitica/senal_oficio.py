"""Señal de oficio en L1 o L3 (P-hecho). Sin texto del turno y sin agregar.

El interruptor nace apagado. La línea 2 no escribe. Si el municipio no
resuelve a DIVIPOLA, no se inventa territorio.
"""
from __future__ import annotations

import logging

from django.db import DatabaseError

logger = logging.getLogger(__name__)

OFICIOS_PILOTO = frozenset({'coach', 'nat'})


def anotar_oficio_si_toca(*, telefono: str, oficio: str) -> bool:
    """True si dejó una señal. Apagado, línea 2 o sin municipio: False."""
    try:
        return _anotar(telefono=telefono, oficio=oficio)
    except (DatabaseError, OSError, TypeError, ValueError):
        logger.exception('senal_oficio')
        return False


def _anotar(*, telefono: str, oficio: str) -> bool:
    from django.conf import settings
    from django.utils import timezone

    from core.analitica.hecho_outbox import emitir_hecho_outbox
    from core.canal.sandbox_canal import phone_id_salida_explicito
    from core.canal.utils_telefono import estudiante_por_telefono
    from core.lineas.perfil import USO_COMPLETA, USO_REGISTRO
    from core.lineas.variante import perfil_de
    from core.models import SenalTerritorial
    from core.territorio.divipola import resolver_territory_id

    if not getattr(settings, 'EKI_HECHO_OFICIO_ENABLED', False):
        return False
    slug = (oficio or '').strip().lower()
    if slug not in OFICIOS_PILOTO:
        return False
    if not phone_id_salida_explicito():
        return False
    if perfil_de().uso not in (USO_COMPLETA, USO_REGISTRO):
        return False
    est = estudiante_por_telefono(telefono)
    if est is None:
        return False
    municipio = (getattr(est, 'municipio', '') or '').strip()
    departamento = (getattr(est, 'departamento', '') or '').strip()
    tid = resolver_territory_id(municipio, departamento)
    if not tid:
        return False
    ventana = int(timezone.now().timestamp()) // 30
    tipo = f'oficio.{slug}'
    org_id = getattr(est, 'cliente_id', None)
    if SenalTerritorial.objects.filter(
        tipo=tipo,
        territory_id=tid[:32],
        fuente='oficio',
        org_id=org_id,
        metadata__ventana=ventana,
    ).exists():
        return False
    senal = SenalTerritorial.objects.create(
        tipo=tipo[:80],
        territory_id=tid[:32],
        org_id=org_id,
        confianza=0.7,
        fuente='oficio',
        occurred_at=timezone.now(),
        metadata={'oficio': slug, 'ventana': ventana},
    )
    emitir_hecho_outbox(
        event_type=tipo,
        payload={'senal_id': senal.pk, 'oficio': slug},
        org_id=org_id,
        territory_id=tid,
        municipio=municipio,
        departamento=departamento,
        actor_tipo='system',
        pii_class='aggregate_ok',
        idempotency_key=f'senal-oficio:{senal.pk}',
    )
    return True
