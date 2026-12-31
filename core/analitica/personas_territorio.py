"""Conteo de personas distintas para el k-anonimato territorial.

Diez eventos de una misma persona son una persona. Solo cuentan filas con
seudónimo; las anónimas y las del sistema no suman al mínimo.
"""
from __future__ import annotations

from collections import defaultdict

from django.conf import settings

CLAVE_ACTOR = 'actor'

# Eventos reales de `aprendizaje.*` → dimensión v0 del contrato.
_DIMENSION_APRENDIZAJE = {
    'aprendizaje.recordatorio_enviado': 'retencion',
    'aprendizaje.recordatorio_respondido': 'retencion',
    'aprendizaje.media_entregada': 'salud_entrega',
    'aprendizaje.media_fallida': 'salud_entrega',
}
_FORMACION = frozenset({
    'aprendizaje.contenido_enviado',
    'aprendizaje.listo_recibido',
    'aprendizaje.evaluacion_respondida',
    'aprendizaje.modulo_iniciado',
    'aprendizaje.modulo_completado',
    'aprendizaje.reto_planteado',
    'aprendizaje.reto_respondido',
})


def contar_personas_activo() -> bool:
    return bool(getattr(settings, 'EKI_TERRITORIO_K_PERSONAS', False))


def dimension_aprendizaje(event_type: str) -> str | None:
    t = (event_type or '').lower()
    if t in _FORMACION:
        return 'actividad_formativa'
    return _DIMENSION_APRENDIZAJE.get(t)


def actor_de(estudiante_id) -> str:
    if not estudiante_id:
        return ''
    from core.agentes.event_engine import seudonimizar_actor

    return seudonimizar_actor('estudiante', estudiante_id)


def actor_de_senal(metadata) -> str:
    if not isinstance(metadata, dict):
        return ''
    return str(metadata.get(CLAVE_ACTOR) or '')


def grupos_por_persona(qs) -> list[dict]:
    """Filas {territory_id, tipo, n, conf} con n = personas distintas."""
    actores: dict[tuple[str, str], set[str]] = defaultdict(set)
    confianzas: dict[tuple[str, str], list[float]] = defaultdict(list)
    for tid, tipo, meta, conf in qs.values_list('territory_id', 'tipo', 'metadata', 'confianza'):
        actor = actor_de_senal(meta)
        if not actor:
            continue
        actores[(tid, tipo)].add(actor)
        confianzas[(tid, tipo)].append(float(conf or 0))
    filas = [
        {
            'territory_id': tid,
            'tipo': tipo,
            'n': len(grupo),
            'conf': sum(confianzas[(tid, tipo)]) / len(confianzas[(tid, tipo)]),
        }
        for (tid, tipo), grupo in actores.items()
    ]
    return sorted(filas, key=lambda f: (-f['n'], f['territory_id']))


def conteo_por_persona(qs_senal, qs_outbox, clasificar, dimensiones, k: int) -> dict:
    """n y cada dimensión en personas. Una dimensión entre 1 y k-1 sale como None."""
    from core.agentes.event_engine import seudonimizar_actor

    anonimos = {'', seudonimizar_actor('system', None)}
    todas: set[str] = set()
    por_dim: dict[str, set[str]] = {d: set() for d in (*dimensiones, 'densidad_senales')}

    def sumar(tipo: str, actor: str, *, senal: bool) -> None:
        todas.add(actor)
        if senal:
            por_dim['densidad_senales'].add(actor)
        dim = dimension_aprendizaje(tipo) or clasificar(tipo)
        if dim in por_dim:
            por_dim[dim].add(actor)

    for tipo, meta in qs_senal.values_list('tipo', 'metadata'):
        actor = actor_de_senal(meta)
        if actor not in anonimos:
            sumar(tipo, actor, senal=True)
    for tipo, actor in qs_outbox.values_list('event_type', 'actor_pseudo').distinct():
        if actor not in anonimos:
            sumar(tipo, actor, senal=False)

    salida: dict[str, int | None] = {
        d: (None if 0 < len(grupo) < k else len(grupo)) for d, grupo in por_dim.items()
    }
    salida['total_agregado'] = len(todas)
    return {'n': len(todas), 'dimensiones_v0': salida}
