"""Llamada al modelo Nat y eventos kill-switch.

Movido desde core.bot_comercial.webhook sin cambiar el turno.
El webhook reexporta estos nombres para que el caller no cambie.
"""
from __future__ import annotations

import logging

from django.db import DatabaseError

logger = logging.getLogger(__name__)

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)


def _emit_kill_switch_evento(pregunta: str, respuesta: str, cliente=None) -> None:
    try:
        from core.agentes.eki_ia_kill_switch import motivo_kill_switch
        from core.agentes.eventos_ia import emit_evento
        from core.models import EventoIA

        motivo = motivo_kill_switch(cliente=cliente)
        emit_evento(
            EventoIA.TIPO_IA_AGENT_TRIGGERED,
            cliente=cliente,
            agente='eki.ia',
            canal='whatsapp_comercial',
            regla_aplicada=motivo,
            modelo='',
            latencia_ms=0,
            input_preview=pregunta,
            output_preview=respuesta,
            metadata={
                'kill_switch': True,
                'llm_llamado': False,
            },
        )
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_emit_kill_switch_fail')


def _completar_nat(client, modelo, messages, max_out, temperatura, cliente_id):
    """Llama al modelo anotando el costo a la org; el contexto de cobro no sobrevive a la llamada."""
    from core.agentes.openai_compat import completar_chat, contexto_uso_llm
    from core.agentes.presupuesto_llm import modelo_segun_presupuesto
    from core.bot_comercial.webhook import _NAT_RESPUESTA

    token_uso = contexto_uso_llm(cliente_id=cliente_id, agente='nati')
    try:
        modelo = modelo_segun_presupuesto(modelo, cliente_id)
        texto = completar_chat(client, modelo, messages, max_out, temperatura)
        _NAT_RESPUESTA.set(texto or '')
        return modelo, texto
    finally:
        token_uso.var.reset(token_uso)