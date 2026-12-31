"""Señal de oficio en L1 o L3 (P-hecho). Sin texto del turno y sin agregar.

El interruptor nace apagado. La línea 2 no escribe. Si el municipio no
resuelve a DIVIPOLA, no se inventa territorio.
"""
from __future__ import annotations

import logging

from django.db import DatabaseError

logger = logging.getLogger(__name__)

OFICIOS_PILOTO = frozenset({'coach', 'nat'})
OFICIOS_TODOS = frozenset({'coach', 'nat', 'ventas', 'finanzas', 'ia_campo'})
# Familia del clasificador que tiene sentido en cada oficio.
FAMILIAS_POR_OFICIO = {
    'nat': ('agro.',),
    'coach': ('empleo.',),
    'ia_campo': ('empleo.',),
}


def asesores_ampliado() -> bool:
    from django.conf import settings

    return bool(getattr(settings, 'EKI_SENALES_ASESORES', False))


def anotar_oficio_si_toca(*, telefono: str, oficio: str, texto: str = '') -> bool:
    """True si dejó una señal. Apagado, línea 2 o sin municipio: False.

    `texto` solo se clasifica en memoria; nunca se guarda.
    """
    try:
        return _anotar(telefono=telefono, oficio=oficio, texto=texto)
    except (DatabaseError, OSError, TypeError, ValueError):
        logger.exception('senal_oficio')
        return False


def _anotar(*, telefono: str, oficio: str, texto: str = '') -> bool:
    from django.conf import settings
    from django.utils import timezone

    from core.analitica.hecho_outbox import emitir_hecho_outbox
    from core.analitica.personas_territorio import CLAVE_ACTOR, actor_de, contar_personas_activo
    from core.canal.sandbox_canal import phone_id_salida_explicito
    from core.canal.utils_telefono import estudiante_por_telefono
    from core.lineas.perfil import USO_COMPLETA, USO_REGISTRO
    from core.lineas.variante import perfil_de
    from core.models import SenalTerritorial
    from core.territorio.divipola import resolver_territory_id

    if not getattr(settings, 'EKI_HECHO_OFICIO_ENABLED', False):
        return False
    ampliado = asesores_ampliado()
    slug = (oficio or '').strip().lower()
    if slug not in (OFICIOS_TODOS if ampliado else OFICIOS_PILOTO):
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
    metadata = {'oficio': slug, 'ventana': ventana}
    actor = actor_de(est.pk) if contar_personas_activo() else ''
    repetida = SenalTerritorial.objects.filter(
        tipo=tipo,
        territory_id=tid[:32],
        fuente='oficio',
        org_id=org_id,
        metadata__ventana=ventana,
    )
    if actor:
        metadata[CLAVE_ACTOR] = actor
        repetida = repetida.filter(metadata__actor=actor)
    if repetida.exists():
        return False
    senal = SenalTerritorial.objects.create(
        tipo=tipo[:80],
        territory_id=tid[:32],
        org_id=org_id,
        confianza=0.7,
        fuente='oficio',
        occurred_at=timezone.now(),
        metadata=metadata,
    )
    emitir_hecho_outbox(
        event_type=tipo,
        payload={'senal_id': senal.pk, 'oficio': slug},
        org_id=org_id,
        territory_id=tid,
        municipio=municipio,
        departamento=departamento,
        actor_tipo='estudiante' if actor else 'system',
        actor_id=est.pk if actor else None,
        pii_class='aggregate_ok',
        idempotency_key=f'senal-oficio:{senal.pk}',
    )
    if ampliado and texto and slug in FAMILIAS_POR_OFICIO:
        from core.analitica.senal_shadow import procesar_senal_shadow_nat

        procesar_senal_shadow_nat(
            texto=texto,
            telefono=telefono,
            cliente=getattr(est, 'cliente', None),
            estudiante=est,
            familias=FAMILIAS_POR_OFICIO[slug],
        )
    return True
