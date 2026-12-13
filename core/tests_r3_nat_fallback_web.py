"""Contrato del fallback web: flag apagado y errores de red no rompen el turno."""
from unittest.mock import patch

import requests
from django.test import SimpleTestCase, override_settings

from core.bot_comercial import fallback_web
from core.bot_comercial import webhook


class FallbackWebComportamientoTests(SimpleTestCase):
    def test_webhook_reexporta_mismo_objeto(self):
        self.assertIs(webhook._contexto_fallback_web_agro, fallback_web._contexto_fallback_web_agro)

    @override_settings(BOT_COMERCIAL_WEB_FALLBACK_ENABLED=False)
    def test_flag_apagado_devuelve_vacio(self):
        texto = webhook._contexto_fallback_web_agro('dosis de urea en maíz')
        self.assertEqual(texto, '')

    @override_settings(BOT_COMERCIAL_WEB_FALLBACK_ENABLED=True)
    @patch('core.bot_comercial.fallback_web.requests.get')
    def test_error_de_red_no_propaga(self, mock_get):
        mock_get.side_effect = requests.ConnectionError('red caída')
        texto = webhook._contexto_fallback_web_agro('cultivo de papa')
        self.assertEqual(texto, '')