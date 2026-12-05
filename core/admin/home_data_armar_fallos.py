"""Conteo de envíos WhatsApp fallidos (bloque de _armar)."""
from __future__ import annotations

from django.db.models import Q


def contar_envios_fallidos_24h(*, puede_log: bool, hace_24) -> int:
    if not puede_log:
        return 0
    from core.models import WhatsappLog

    return (
        WhatsappLog.objects.filter(tipo='SENT', fecha__gte=hace_24)
        .filter(
            Q(estado__iexact='failed')
            | Q(estado__iexact='undelivered')
            | Q(estado__iexact='error')
            | (Q(error_codigo__isnull=False) & ~Q(error_codigo=''))
        )
        .count()
    )