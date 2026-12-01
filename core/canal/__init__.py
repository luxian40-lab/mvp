"""Dominio canal WhatsApp.

API preferida de producto (R5):

- Envío / formato: ``core.canal.envios``
- Línea Meta / phone_id: ``core.canal.sandbox_canal``
- Sender intercambiable: ``core.lineas.sender.sender_de_linea``

Los módulos ``core.canal.twilio_*`` son cocina o API Twilio real (demo, HSM,
firma inbound). Meta Graph es el canal de producto; el nombre ``twilio`` en
esos archivos no implica que el alumno salga por Twilio.

No reexportar Sender aquí: ``core.lineas.sender`` debe importarse desde arriba
para no cerrar el ciclo de imports.
"""
from __future__ import annotations

import importlib

_ATTRS = {
    'enviar_whatsapp': ('core.canal.envios', 'enviar_whatsapp'),
    'enviar_whatsapp_twilio': ('core.canal.envios', 'enviar_whatsapp_twilio'),
    'formatear_numero_whatsapp': ('core.canal.envios', 'formatear_numero_whatsapp'),
    'phone_ids_meta': ('core.canal.sandbox_canal', 'phone_ids_meta'),
    'phone_id_de_salida': ('core.canal.sandbox_canal', 'phone_id_de_salida'),
    'salida_por_phone_id': ('core.canal.sandbox_canal', 'salida_por_phone_id'),
    'CANAL_META': ('core.canal.wa_canal', 'CANAL_META'),
    'CANAL_TWILIO': ('core.canal.wa_canal', 'CANAL_TWILIO'),
    'canal_webhook': ('core.canal.wa_canal', 'canal_webhook'),
}


def __getattr__(name: str):
    spec = _ATTRS.get(name)
    if spec is None:
        raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
    mod_path, attr = spec
    return getattr(importlib.import_module(mod_path), attr)


__all__ = list(_ATTRS)
