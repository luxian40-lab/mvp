"""Sesión e historial del bot comercial.

Movido desde core.bot_comercial.webhook sin cambiar el turno.
El webhook reexporta estos nombres para que el caller no cambie.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.db import DatabaseError

from core.models import WhatsappLog

logger = logging.getLogger(__name__)

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)


def _bot_comercial_historial_reciente(telefono: str, max_turnos: int = 6, max_chars: int = 1200) -> str:
    """Construye memoria de conversación comercial desde WhatsappLog."""
    if not telefono:
        return ''

    try:
        max_turnos = int(max_turnos or 6)
    except (TypeError, ValueError):
        max_turnos = 6
    # Sandbox / memoria larga: hasta 28 pares; prod típico sigue en 12 vía settings.
    max_turnos = max(2, min(max_turnos, 28))

    try:
        max_chars = int(max_chars or 1200)
    except (TypeError, ValueError):
        max_chars = 1200
    max_chars = max(300, min(max_chars, 8000))

    logs_qs = WhatsappLog.objects.filter(
            telefono=telefono,
            agente_usado='BOT_COMERCIAL',
        ).exclude(mensaje__isnull=True).exclude(mensaje='')

    # Sandbox: corte de memoria solo con *reiniciar* (no al entrar a Agrónomo)
    try:
        from core.sandbox_menu import memoria_corte_nat

        corte = memoria_corte_nat(telefono)
        if corte is not None:
            logs_qs = logs_qs.filter(fecha__gte=corte)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_memoria_corte_fail')

    logs = list(logs_qs.order_by('-fecha')[: (max_turnos * 3)])

    if not logs:
        return ''

    import re

    lineas = []
    for log in reversed(logs):
        texto = re.sub(r'\s+', ' ', str(log.mensaje or '').strip())
        if not texto:
            continue
        if texto.startswith('[MEDIA:'):
            continue

        if len(texto) > 260:
            texto = f"{texto[:257]}..."

        tipo = str(log.tipo or '').upper()
        rol = 'Cliente' if tipo == 'INCOMING' else 'Bot'
        lineas.append(f"{rol}: {texto}")

    if not lineas:
        return ''

    # Recorta por caracteres conservando las líneas más recientes.
    salida = []
    total = 0
    for linea in reversed(lineas):
        costo = len(linea) + 1
        if total + costo > max_chars:
            break
        salida.append(linea)
        total += costo

    salida.reverse()
    return '\n'.join(salida)


def _obtener_o_crear_sesion_comercial(telefono: str, cliente=None, horas_expira: int = 4):
    from django.utils import timezone as _tz
    from core.models import SesionComercial

    telefono = (telefono or '').strip()
    if not telefono:
        return None
    ahora = _tz.now()
    delta = timedelta(hours=max(1, int(horas_expira or 4)))
    sesion = (
        SesionComercial.objects.filter(telefono=telefono)
        .order_by('-fecha_ultimo_mensaje')
        .first()
    )
    if not sesion:
        return SesionComercial.objects.create(telefono=telefono, cliente=cliente)

    if sesion.fecha_ultimo_mensaje and sesion.fecha_ultimo_mensaje < (ahora - delta):
        sesion.historial_mensajes = []
        sesion.cliente = cliente
        sesion.save(update_fields=['historial_mensajes', 'cliente', 'fecha_ultimo_mensaje'])
    elif cliente and sesion.cliente_id != getattr(cliente, 'id', None):
        sesion.cliente = cliente
        sesion.save(update_fields=['cliente', 'fecha_ultimo_mensaje'])
    return sesion


def _actualizar_sesion_comercial(sesion, mensaje_usuario: str, respuesta_bot: str):
    if sesion is None:
        return
    historial = list(sesion.historial_mensajes or [])
    historial.append({'role': 'user', 'content': (mensaje_usuario or '')[:3000]})
    historial.append({'role': 'assistant', 'content': (respuesta_bot or '')[:3000]})
    if len(historial) > 20:
        historial = historial[-20:]
    sesion.historial_mensajes = historial
    sesion.save(update_fields=['historial_mensajes', 'fecha_ultimo_mensaje'])
