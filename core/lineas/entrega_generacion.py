"""Una respuesta nueva deja vieja la cola de burbujas del turno anterior.

El [DELAY] sigue en Celery. Si la persona ya escribió (Compañero, reto, nota),
esas burbujas no pueden llegar encima. La generación vive en cache: la ven
el web y el worker, sin fila nueva.
"""
from __future__ import annotations

from contextvars import ContextVar

_turno_gen: ContextVar[int | None] = ContextVar('eki_entrega_gen', default=None)


def _telefono(valor) -> str:
    from core.agentes.nati import normalizar_telefono_whatsapp

    return normalizar_telefono_whatsapp(str(valor or '')) or str(valor or '').strip()


def abrir_turno_entrega(telefono) -> int:
    """Siguiente generación. La cola del turno anterior queda vencida."""
    tel = _telefono(telefono)
    if not tel:
        return 0
    from django.core.cache import cache

    clave = f'eki:entrega:gen:{tel}'
    try:
        n = int(cache.incr(clave))
    except ValueError:
        cache.set(clave, 1, timeout=None)
        n = 1
    _turno_gen.set(n)
    return n


def generacion_actual(telefono) -> int:
    from django.core.cache import cache

    tel = _telefono(telefono)
    if not tel:
        return 0
    return int(cache.get(f'eki:entrega:gen:{tel}') or 0)


def fijar_generacion(generacion) -> None:
    """La continuación de Celery sella sus pausas con la generación que la creó."""
    if generacion:
        _turno_gen.set(int(generacion))


def generacion_de_este_turno() -> int | None:
    return _turno_gen.get()


def entrega_vigente(telefono, generacion) -> bool:
    """Sin generación (tarea vieja o un envío que no nació de un turno) sigue."""
    if not generacion:
        return True
    return generacion_actual(telefono) == int(generacion)
