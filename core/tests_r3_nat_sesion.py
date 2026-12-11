"""La sesión de Nat vive en otro módulo; webhook.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from core.bot_comercial import sesion
from core.bot_comercial import webhook


class SesionMismoObjetoTests(SimpleTestCase):
    def test_nombre_publico_es_el_mismo_objeto(self):
        nombres = (
            '_bot_comercial_historial_reciente',
            '_obtener_o_crear_sesion_comercial',
            '_actualizar_sesion_comercial',
        )
        for nombre in nombres:
            self.assertIs(getattr(webhook, nombre), getattr(sesion, nombre), nombre)
