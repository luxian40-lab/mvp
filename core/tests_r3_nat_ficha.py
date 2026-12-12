"""La ficha Nat vive en otro módulo; webhook.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from core.bot_comercial import ficha
from core.bot_comercial import webhook


class FichaMismoObjetoTests(SimpleTestCase):
    def test_nombre_publico_es_el_mismo_objeto(self):
        nombres = (
            '_perfil_para_nat',
            '_telefono_linea_principal',
            '_toca_ficha_nat',
            '_despues_de_nat',
        )
        for nombre in nombres:
            self.assertIs(getattr(webhook, nombre), getattr(ficha, nombre), nombre)