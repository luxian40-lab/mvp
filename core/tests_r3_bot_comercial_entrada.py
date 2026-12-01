"""R3: caracterización de entradas tempranas del webhook Nat (antes de partir)."""
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase, override_settings

from core.bot_comercial.webhook import _procesar_bot_comercial_twilio_webhook_cuerpo
from core.models import WhatsappLog


def _base(**extra):
    data = {
        'From': 'whatsapp:+573001112233',
        'To': 'whatsapp:+573001111111',
        'Body': 'hola',
        'MessageSid': 'SMr3entrada1',
        'NumMedia': '0',
    }
    data.update(extra)
    return data


@override_settings(
    BOT_COMERCIAL_WHATSAPP_NUMBER='573001111111',
    BOT_COMERCIAL_SANDBOX_NUMBER='14155238886',
    BOT_COMERCIAL_FORCE_ROUTING=False,
)
class EntradaBotComercialTests(TestCase):
    def test_status_callback_registra_y_sale(self):
        with patch(
            'core.bot_comercial.webhook._registrar_estado_twilio_callback',
        ) as reg:
            out = _procesar_bot_comercial_twilio_webhook_cuerpo({
                'MessageStatus': 'delivered',
                'MessageSid': 'SMstatus1',
                'From': 'whatsapp:+573001112233',
                'To': 'whatsapp:+573001111111',
            })
        self.assertIsNone(out)
        reg.assert_called_once()
        self.assertFalse(WhatsappLog.objects.filter(mensaje_id='SMstatus1').exists())

    def test_duplicado_incoming_no_vuelve_a_crear_log(self):
        WhatsappLog.objects.create(
            telefono='573001112233',
            mensaje='hola',
            mensaje_id='SMdup1',
            tipo='INCOMING',
            agente_usado='BOT_COMERCIAL',
        )
        with patch('core.canal.envios.enviar_whatsapp_twilio') as enviar:
            _procesar_bot_comercial_twilio_webhook_cuerpo(_base(MessageSid='SMdup1'))
        enviar.assert_not_called()
        self.assertEqual(
            WhatsappLog.objects.filter(mensaje_id='SMdup1', tipo='INCOMING').count(),
            1,
        )

    def test_to_no_comercial_sin_forzar_ignora(self):
        with patch('core.canal.envios.enviar_whatsapp_twilio') as enviar:
            _procesar_bot_comercial_twilio_webhook_cuerpo(_base(
                To='whatsapp:+573008888888',
                MessageSid='SMignora1',
            ))
        enviar.assert_not_called()
        self.assertFalse(
            WhatsappLog.objects.filter(mensaje_id='SMignora1').exists()
        )

    def test_sin_body_ni_media_ignora(self):
        with patch('core.canal.envios.enviar_whatsapp_twilio') as enviar:
            _procesar_bot_comercial_twilio_webhook_cuerpo(_base(
                Body='',
                MessageSid='SMvacio1',
                NumMedia='0',
            ))
        enviar.assert_not_called()
        self.assertFalse(
            WhatsappLog.objects.filter(mensaje_id='SMvacio1').exists()
        )


class EntradaHelpersShapeTests(SimpleTestCase):
    """Contrato mínimo: el módulo de entrada existirá y devolverá None o dict."""

    def test_placeholder_hasta_extraer(self):
        # Tras R3.1 este test apunta a core.bot_comercial.entrada.preparar_entrada.
        self.assertTrue(callable(_procesar_bot_comercial_twilio_webhook_cuerpo))
