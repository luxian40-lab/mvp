"""Cómputo batch de % avance (misma regla que ProgresoEstudiante.porcentaje_avance)."""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable

from core.models import Curso, Modulo, ModuloCompletado, ProgresoEstudiante


def _pub_ids_por_curso(curso_ids: set[int]) -> dict[int, set[int]]:
    if not curso_ids:
        return {}
    modo_clases = {
        cid
        for cid, modo in Curso.objects.filter(id__in=curso_ids).values_list('id', 'modo_aula')
        if (modo or Curso.MODO_AULA_MODULOS) == Curso.MODO_AULA_CLASES
    }
    pub: dict[int, set[int]] = {cid: set() for cid in curso_ids}
    for cid, mid, publicado_wa in Modulo.objects.filter(curso_id__in=curso_ids).values_list(
        'curso_id', 'id', 'publicado_wa'
    ):
        if cid in modo_clases or publicado_wa:
            pub[cid].add(mid)
    return pub


def mapa_porcentaje_avance(progreso_ids: Iterable[int]) -> dict[int, int]:
    """Un dict progreso_id → entero 0–100; consultas fijas, sin N+1 por fila."""
    ids = [pid for pid in progreso_ids if pid]
    if not ids:
        return {}

    progresos = list(
        ProgresoEstudiante.objects.filter(pk__in=ids).only('id', 'curso_id', 'completado')
    )
    curso_ids = {p.curso_id for p in progresos if p.curso_id}
    pub_by_curso = _pub_ids_por_curso(curso_ids)
    comps_by_prog: dict[int, set[int]] = defaultdict(set)
    for progreso_id, modulo_id in ModuloCompletado.objects.filter(
        progreso_id__in=ids
    ).values_list('progreso_id', 'modulo_id'):
        comps_by_prog[progreso_id].add(modulo_id)

    out: dict[int, int] = {}
    for p in progresos:
        if p.completado:
            out[p.id] = 100
            continue
        pub = pub_by_curso.get(p.curso_id) or set()
        total = len(pub)
        if not total:
            out[p.id] = 0
            continue
        done = len(comps_by_prog.get(p.id, set()) & pub)
        out[p.id] = int(done * 100 / total)
    return out


def porcentaje_avance_cached(progreso: ProgresoEstudiante, mapa: dict[int, int]) -> int:
    """Lectura desde mapa; fallback al método si el id no está."""
    if progreso.id in mapa:
        return mapa[progreso.id]
    return progreso.porcentaje_avance()