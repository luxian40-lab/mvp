"""Resolución municipio/departamento texto libre → código DIVIPOLA (5 dígitos).

No importa `portal` directamente: usa el puente ya registrado
(`core.analitica.territorio` → `core.puentes` → geo_catalogo).
Si el catálogo aún no está cargado o no hay match, devuelve '' (no inventa ID).
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def resolver_territory_id(
    municipio: str,
    departamento: str | None = None,
) -> str:
    """
    API estable Arco A.

    Returns:
        Código DIVIPOLA de 5 dígitos, o '' si no hay municipio / no mapea.
    """
    mun = (municipio or '').strip()
    if not mun:
        return ''
    depto = (departamento or '').strip()
    try:
        from core.analitica.territorio import resolver_territorio

        ubic = resolver_territorio(mun, depto)
        tid = (getattr(ubic, 'territory_id', None) or '').strip()
        if tid.isdigit():
            return tid.zfill(5)[:32]
        return tid[:32]
    except Exception:
        logger.debug(
            'resolver_territory_id falló mun=%r depto=%r',
            mun[:40],
            depto[:40],
            exc_info=True,
        )
        return ''
