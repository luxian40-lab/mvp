"""Puente WhatsApp: lista de agentes → el mismo motor local.

La sesión vive en caché. No toca el curso ni el cupo de los oficios.
"""
from __future__ import annotations

from django.conf import settings
from django.core.cache import cache

from core.entrevistas.sesion import abrir
from core.entrevistas.turno import turno

FILA = ('entrevistas', 'Entrevistas', 'Practicar una entrevista de trabajo')
_TTL = 24 * 3600
_SALIR_LISTA = frozenset({'salir', 'terminar', 'cancelar'})


def _tel(telefono: str) -> str:
    from core.agentes.nati import normalizar_telefono_whatsapp

    return normalizar_telefono_whatsapp(telefono or '')


def _allowlist() -> set[str]:
    bruto = getattr(settings, 'EKI_ENTREVISTAS_TELEFONOS', '') or ''
    salida = set()
    for parte in str(bruto).replace(';', ',').split(','):
        tel = _tel(parte.strip())
        if tel:
            salida.add(tel)
    return salida


def visible_para(telefono: str) -> bool:
    if getattr(settings, 'EKI_ENTREVISTAS_ENABLED', False):
        return True
    tel = _tel(telefono)
    if not tel:
        return False
    lista = _allowlist()
    if tel in lista:
        return True
    cola = tel[-10:]
    return any(item.endswith(cola) for item in lista)


def _clave(telefono: str) -> str:
    phone_id = ''
    try:
        from core.canal.sandbox_canal import phone_id_de_salida

        phone_id = str(phone_id_de_salida() or '')
    except Exception:
        phone_id = ''
    return f'eki:entrevistas:{phone_id}:{_tel(telefono)}'


def olvidar(telefono: str) -> None:
    cache.delete(_clave(telefono))


def atender(telefono: str, body: str, *, saludo: bool = False, reinicio: bool = False) -> str:
    """Un mensaje de WhatsApp → un texto de eki Entrevistas."""
    if reinicio or saludo or cache.get(_clave(telefono)) is None:
        sesion, texto = abrir()
        cache.set(_clave(telefono), sesion, _TTL)
        if saludo or reinicio or not (body or '').strip():
            return texto
    sesion = cache.get(_clave(telefono)) or abrir()[0]
    sesion, texto = turno(sesion, body or '')
    if (sesion.get('momento') or '') == 'fin' or (body or '').strip().lower() in _SALIR_LISTA:
        olvidar(telefono)
    else:
        cache.set(_clave(telefono), sesion, _TTL)
    return texto
