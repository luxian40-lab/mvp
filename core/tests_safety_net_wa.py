"""Corte T6: safety net Meta sale por Graph, suelta el lock y no instancia Twilio."""
import time
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from core.canal.safety_net_wa import (
    AGENTE_SAFETY_NET,
    TEXTO_PROBLEMA_TECNICO,
    enviar_safety_net,
)
from core.conversacion.response_templates import (
    _turno_estudiante,
    soltar_turno_entrega_actual,
)
from core.models import Cliente, Estudiante


TEL = '+573001112233'
PHONE_ID = 'pid_linea_1'


class SafetyNetMetaTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nombre='Org T6', activo=True)
        self.est = Estudiante.objects.create(
            cedula='T6_1',
            nombre='Alumno T6',
            telefono=TEL,
            cliente=self.cliente,
            activo=True,
            estado_chat='ACTIVO',
            estado_onboarding='completado',
            acepto_terminos=True,
            contexto_temporal={
                '_leccion_enviando': True,
                '_ts_leccion': time.time(),
            },
        )
        self._token = _turno_estudiante.set(self.est.id)

    def tearDown(self):
        _turno_estudiante.reset(self._token)
        soltar_turno_entrega_actual()

    def _post_meta(self):
        return {
            'From': f'whatsapp:{TEL}',
            'MessageSid': 'wamid.t6',
            '_eki_proveedor': 'meta',
            '_eki_phone_number_id': PHONE_ID,
        }

    def test_meta_usa_sender_y_no_instancia_twilio(self):
        sender = MagicMock()
        sender.texto.return_value = {'ok': True}
        with (
            patch('core.lineas.sender.sender_de_linea', return_value=sender) as factory,
            patch('twilio.rest.Client') as twilio_client,
        ):
            ok = enviar_safety_net(self._post_meta(), RuntimeError('boom'))

        self.assertTrue(ok)
        factory.assert_called_once_with(PHONE_ID)
        sender.texto.assert_called_once_with(
            TEL, TEXTO_PROBLEMA_TECNICO, agente=AGENTE_SAFETY_NET,
        )
        twilio_client.assert_not_called()

    def test_meta_suelta_lock_fresco(self):
        sender = MagicMock()
        sender.texto.return_value = {'ok': True}
        with patch('core.lineas.sender.sender_de_linea', return_value=sender):
            enviar_safety_net(self._post_meta(), RuntimeError('boom'))

        self.est.refresh_from_db()
        self.assertNotIn('_leccion_enviando', self.est.contexto_temporal or {})

    def test_meta_suelta_lock_aunque_falle_el_envio(self):
        sender = MagicMock()
        sender.texto.side_effect = RuntimeError('graph')
        with patch('core.lineas.sender.sender_de_linea', return_value=sender):
            ok = enviar_safety_net(self._post_meta(), RuntimeError('boom'))

        self.assertFalse(ok)
        self.est.refresh_from_db()
        self.assertNotIn('_leccion_enviando', self.est.contexto_temporal or {})

    def test_log_safety_net_wa_incluye_phone_id(self):
        sender = MagicMock()
        sender.texto.return_value = {'ok': True}
        with (
            patch('core.lineas.sender.sender_de_linea', return_value=sender),
            patch('core.canal.safety_net_wa.logger') as log,
        ):
            enviar_safety_net(self._post_meta(), ValueError('x'))

        log.error.assert_called()
        args = log.error.call_args[0]
        self.assertEqual(args[0], 'safety_net_wa canal=%s phone_id=%s sid=%s causa=%s')
        self.assertEqual(args[1], 'meta')
        self.assertEqual(args[2], PHONE_ID)
        self.assertEqual(args[4], 'ValueError')


@override_settings(
    TWILIO_ACCOUNT_SID='ACtest',
    TWILIO_AUTH_TOKEN='tok',
    TWILIO_PHONE_NUMBER='whatsapp:+14155550100',
)
class SafetyNetTwilioTests(TestCase):
    def test_twilio_usa_client_cuando_no_es_meta(self):
        messages = MagicMock()
        client = MagicMock()
        client.messages = messages
        with patch('twilio.rest.Client', return_value=client) as factory:
            ok = enviar_safety_net(
                {'From': f'whatsapp:{TEL}', 'MessageSid': 'SMt6'},
                RuntimeError('boom'),
            )

        self.assertTrue(ok)
        factory.assert_called_once()
        messages.create.assert_called_once()
        kwargs = messages.create.call_args.kwargs
        self.assertEqual(kwargs['body'], TEXTO_PROBLEMA_TECNICO)
        self.assertEqual(kwargs['to'], f'whatsapp:{TEL}')
