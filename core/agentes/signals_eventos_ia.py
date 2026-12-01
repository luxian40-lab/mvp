"""Señales para emitir eventos IA observables (Parte 2A)."""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from core.models import ModuloCompletado

logger = logging.getLogger(__name__)


@receiver(post_save, sender=ModuloCompletado)
def emitir_evento_modulo_completado(sender, instance, created, **kwargs):
    if not created:
        return
    try:
        from core.agentes.eventos_ia import emit_modulo_completado

        emit_modulo_completado(instance, origen='signal')
    except Exception:
        logger.exception('signal_emit_modulo_completado_fail')
