"""Diploma de WhatsApp solo si la línea pide la nota 1–10 y ya está guardada.

La línea 2 tiene nota_cierre apagada: sigue emitiendo sin NPS.
Sin phone id de turno, perfil_de cae en la línea principal (sí pide nota).
"""
from __future__ import annotations

import contextvars

_reserva_dueno = contextvars.ContextVar('eki_diploma_reserva_dueno', default=None)
_reserva_profundidad = contextvars.ContextVar('eki_diploma_reserva_n', default=0)


def omite_diploma_sin_nota(estudiante, curso) -> bool:
    if estudiante is None or curso is None:
        return False
    from core.lineas.variante import perfil_de
    from core.models import NotaCierreCurso

    if not perfil_de().nota_cierre:
        return False
    return not NotaCierreCurso.objects.filter(
        estudiante_id=getattr(estudiante, 'pk', None),
        curso_id=getattr(curso, 'pk', None),
    ).exists()


def perfil_del_diploma(estudiante, curso):
    """Línea que cursa esta persona. None si no hay turno ni fila de ese curso.

    Sin línea no se asume la principal: Celery y el admin no deben inventarla.
    """
    from core.canal.sandbox_canal import phone_id_salida_explicito
    from core.lineas.variante import perfil_de

    phone = str(phone_id_salida_explicito() or '').strip()
    if phone:
        return perfil_de(phone)
    if estudiante is None or curso is None:
        return None
    from core.conversacion.estado_linea import EstadoLinea

    curso_id = getattr(curso, 'pk', None)
    filas = EstadoLinea.objects.filter(estudiante_id=getattr(estudiante, 'pk', None))
    for fila in filas:
        activo = (fila.contexto_temporal or {}).get('curso_activo_id')
        if activo is not None and str(activo) == str(curso_id):
            return perfil_de(fila.phone_id)
    return None


def omite_envio_sin_nota(estudiante, curso) -> bool:
    """True si la línea de esta persona pide la nota y todavía no está."""
    perfil = perfil_del_diploma(estudiante, curso)
    if perfil is None or not perfil.nota_cierre:
        return False
    from core.models import NotaCierreCurso

    return not NotaCierreCurso.objects.filter(
        estudiante_id=getattr(estudiante, 'pk', None),
        curso_id=getattr(curso, 'pk', None),
    ).exists()


def reservar_envio_diploma(certificado, *, forzar: bool = False) -> bool:
    """Un solo envío automático. El reenvío manual pasa forzar=True.

    La misma llamada puede reservar otra vez: la plantilla y la imagen de
    sesión son un solo envío. Otra tarea, con el candado puesto, no entra.
    El candado de verdad es enviado_whatsapp, que queda al confirmar.
    """
    if certificado is None:
        return False
    pk = getattr(certificado, 'pk', None)
    if pk is not None and _reserva_dueno.get() == pk:
        _reserva_profundidad.set(_reserva_profundidad.get() + 1)
        return True
    if not forzar and getattr(certificado, 'enviado_whatsapp', False):
        return False
    if not forzar and omite_envio_sin_nota(
        getattr(certificado, 'estudiante', None),
        getattr(certificado, 'curso', None),
    ):
        return False
    from django.core.cache import cache

    if not cache.add(f'eki:diploma:envio:{pk}', 1, timeout=180):
        return False
    if pk is not None:
        _reserva_dueno.set(pk)
        _reserva_profundidad.set(1)
    return True


def soltar_reserva_diploma(certificado) -> None:
    if certificado is None or not getattr(certificado, 'pk', None):
        return
    pk = certificado.pk
    if _reserva_dueno.get() == pk:
        queda = _reserva_profundidad.get() - 1
        if queda > 0:
            _reserva_profundidad.set(queda)
            return
        _reserva_dueno.set(None)
        _reserva_profundidad.set(0)
    from django.core.cache import cache

    cache.delete(f'eki:diploma:envio:{pk}')
