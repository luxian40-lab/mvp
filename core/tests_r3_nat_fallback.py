"""El fallback de Nat vive en otro módulo; webhook.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from core.bot_comercial import fallback
from core.bot_comercial import webhook


class FallbackMismoObjetoTests(SimpleTestCase):
    def test_nombre_publico_es_el_mismo_objeto(self):
        nombres = (
            '_bot_comercial_sin_contexto_natural',
            '_extraer_texto_archivo_simple',
            '_contexto_fallback_desde_documentos',
            '_normalizar_consulta_web',
            '_bot_comercial_respuesta_sin_llm',
        )
        for nombre in nombres:
            self.assertIs(getattr(webhook, nombre), getattr(fallback, nombre), nombre)
