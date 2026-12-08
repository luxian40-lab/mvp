"""Organización y reglas de carga sintética (P4-full)."""
from __future__ import annotations

from django.conf import settings

SLUG_ORG_CARGA = 'carga-sintetica'
NIT_ORG_CARGA = '900888001-0'
MARCADOR_NOTAS = f'eki_slug={SLUG_ORG_CARGA}'


def cliente_es_carga_sintetica(cliente) -> bool:
    if cliente is None:
        return False
    notas = (getattr(cliente, 'notas_internas', None) or '')
    return MARCADOR_NOTAS in notas or SLUG_ORG_CARGA in notas


def telefono_bloqueado_carga(telefono: str) -> bool:
    """Bloquea envíos a estudiantes de la org sintética fuera del entorno de carga."""
    if getattr(settings, 'EKI_ENTORNO_CARGA', False):
        return False
    from core.models import Estudiante

    digitos = ''.join(ch for ch in str(telefono or '') if ch.isdigit())
    if not digitos:
        return False
    est = Estudiante.objects.filter(telefono=digitos).select_related('cliente').first()
    if est is None or est.cliente_id is None:
        return False
    return cliente_es_carga_sintetica(est.cliente)


def respuesta_bloqueo_carga() -> dict:
    return {
        'success': False,
        'mensaje_id': None,
        'response': 'carga_sintetica_bloqueada',
    }