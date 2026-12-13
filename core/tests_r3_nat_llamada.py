"""La llamada Nat vive en otro módulo; webhook.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from core.bot_comercial import llamada
from core.bot_comercial import webhook


class LlamadaMismoObjetoTests(SimpleTestCase):
    def test_nombre_publico_es_el_mismo_objeto(self):
        nombres = (
            '_completar_nat',
            '_emit_kill_switch_evento',
        )
        for nombre in nombres:
            self.assertIs(getattr(webhook, nombre), getattr(llamada, nombre), nombre)