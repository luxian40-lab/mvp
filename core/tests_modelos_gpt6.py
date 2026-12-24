"""Defaults gpt-6 y reasoning_effort que esos modelos aceptan."""
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from core.agentes.openai_compat import chat_completion_token_kwargs, completar_chat


class ModelosGpt6Tests(SimpleTestCase):
    def test_defaults_siguen_el_cuadro_oficial(self):
        from django.conf import settings

        self.assertEqual(settings.EKI_ASESORIA_MODELO, 'gpt-6.1-terra')
        self.assertEqual(settings.EKI_ASESORIA_ENTRADA_MODELO, 'gpt-6-luna')
        self.assertEqual(settings.BOT_COMERCIAL_OPENAI_MODEL, 'gpt-6.1-terra')
        self.assertEqual(settings.BOT_COMERCIAL_MODEL_TECNICO, 'gpt-6.2-sol')
        self.assertEqual(settings.BOT_COMERCIAL_MODEL_ROUTER, 'gpt-6-luna')
        self.assertEqual(settings.BOT_COMERCIAL_VISION_MODEL, 'gpt-6.1-terra')
        self.assertEqual(settings.BOT_COMERCIAL_WEB_SEARCH_MODEL, 'gpt-6.1-terra')
        precios = settings.LLM_PRECIOS_USD_POR_MTOK
        self.assertEqual(tuple(precios['gpt-6-luna']), (precios['gpt-6-luna'][0], precios['gpt-6-luna'][1]))
        self.assertEqual(str(precios['gpt-6.1-terra'][0]), '1.00')
        self.assertEqual(str(precios['gpt-6.2-sol'][0]), '2.00')
        self.assertEqual(str(precios['gpt-6-luna'][0]), '0.10')

    def test_terra_no_manda_minimal(self):
        kwargs = chat_completion_token_kwargs(
            'gpt-6.1-terra', 100, reasoning_effort='minimal',
        )
        self.assertEqual(kwargs['reasoning_effort'], 'low')

    def test_reintento_usa_low(self):
        vacio = MagicMock(choices=[MagicMock(message=MagicMock(content=''))])
        bueno = MagicMock(choices=[MagicMock(message=MagicMock(content='ok'))])
        client = MagicMock()
        client.chat.completions.create.side_effect = [vacio, bueno]
        with patch('core.agentes.presupuesto_llm.debe_degradar', return_value=False), patch(
            'core.agentes.openai_compat._registrar_uso',
        ):
            texto = completar_chat(client, 'gpt-6.1-terra', [{'role': 'user', 'content': 'x'}], 100)
        self.assertEqual(texto, 'ok')
        segundo = client.chat.completions.create.call_args_list[1].kwargs
        self.assertEqual(segundo.get('reasoning_effort'), 'low')
        self.assertNotEqual(segundo.get('reasoning_effort'), 'minimal')
