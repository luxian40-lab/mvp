"""El reto final no pasa por el router de asesoría de la línea principal."""

from unittest.mock import patch

from django.test import TestCase, override_settings

from core.conversacion.estado_linea import EstadoLinea
from core.lineas.principal.reto_guarda import esta_en_reto_final
from core.models import Cliente, Estudiante, SandboxCanalSesion
from core.sandbox_menu import MODO_AGENTES, dispatch_sandbox_menu

PHONE_ID = '495439026995771'
TEL = '573001234599'


@override_settings(
    SANDBOX_MENU_ENABLED=True,
    SANDBOX_WHATSAPP_PHONE_ID=PHONE_ID,
    BOT_COMERCIAL_SANDBOX_NUMBER='14155238886',
    BOT_COMERCIAL_WHATSAPP_NUMBER='573001111111',
    LINEA_META_PLAN_DEFAULT='curso_asesor',
    LINEA_META_SOLO_REGISTRADOS=False,
)
class RetoGuardaTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Org Reto Guarda',
            nit='900555001-1',
            contacto_principal='Admin',
            email='reto_guarda@test.com',
            telefono='573009990001',
            activo=True,
        )

    def _estudiante(self, estado_onboarding):
        return Estudiante.objects.create(
            cedula='9955001',
            nombre='Laura Reto',
            telefono=TEL,
            cliente=self.cliente,
            estado_chat='ACTIVO',
            estado_onboarding=estado_onboarding,
            acepto_terminos=True,
            activo=True,
        )

    def _habeas(self):
        SandboxCanalSesion.objects.update_or_create(
            telefono=TEL, defaults={'habeas_aceptado': True, 'modo': MODO_AGENTES},
        )

    def test_reto_en_la_linea_principal_se_detecta(self):
        est = self._estudiante('esperando_respuesta_reto')
        EstadoLinea.objects.create(
            estudiante=est, phone_id=PHONE_ID, estado_chat='ACTIVO',
            estado_onboarding='esperando_respuesta_reto', contexto_temporal={'tipo': 'reto_facilitador'},
        )
        self.assertTrue(esta_en_reto_final(TEL))

    def test_otro_estado_no_es_reto(self):
        est = self._estudiante('completado')
        EstadoLinea.objects.create(
            estudiante=est, phone_id=PHONE_ID, estado_chat='ACTIVO',
            estado_onboarding='completado', contexto_temporal={},
        )
        self.assertFalse(esta_en_reto_final(TEL))

    def test_sin_estudiante_no_es_reto(self):
        self.assertFalse(esta_en_reto_final('573000000000'))

    def test_reto_no_entra_a_asesoria_aunque_la_sesion_este_en_agentes(self):
        est = self._estudiante('esperando_respuesta_reto')
        EstadoLinea.objects.create(
            estudiante=est, phone_id=PHONE_ID, estado_chat='ACTIVO',
            estado_onboarding='esperando_respuesta_reto', contexto_temporal={'tipo': 'reto_facilitador'},
        )
        self._habeas()
        with patch('core.sandbox_menu.enviar_texto_sandbox', return_value={'success': True}) as send, \
                patch('core.sandbox_menu.enviar_menu_agentes', return_value={'success': True}) as menu:
            out = dispatch_sandbox_menu({
                'From': f'whatsapp:+{TEL}',
                'To': 'whatsapp:+14155238886',
                'Body': 'entrega del certificado',
            })
        self.assertIsNone(out)
        send.assert_not_called()
        menu.assert_not_called()

    def test_meta_en_reto_sigue_al_curso(self):
        from django.http import HttpResponse

        from core.views.webhook_meta import _aplicar_sandbox_menu

        est = self._estudiante('esperando_respuesta_reto')
        EstadoLinea.objects.create(
            estudiante=est, phone_id=PHONE_ID, estado_chat='ACTIVO',
            estado_onboarding='esperando_respuesta_reto', contexto_temporal={'tipo': 'reto_facilitador'},
        )
        self._habeas()
        with patch('core.views.webhook_meta._procesar_twilio_webhook', return_value=HttpResponse('OK')) as curso:
            resp = _aplicar_sandbox_menu({
                'From': f'whatsapp:+{TEL}',
                'To': 'whatsapp:+14155238886',
                'Body': 'mi respuesta al reto',
                'MessageSid': 'wamid.test.reto.meta.1',
                '_eki_proveedor': 'meta',
                '_eki_phone_number_id': PHONE_ID,
            })
        self.assertEqual(resp.status_code, 200)
        curso.assert_called_once()

    def test_fuera_de_reto_el_router_de_asesoria_sigue_igual(self):
        est = self._estudiante('completado')
        EstadoLinea.objects.create(
            estudiante=est, phone_id=PHONE_ID, estado_chat='ACTIVO',
            estado_onboarding='completado', contexto_temporal={},
        )
        self._habeas()
        with patch('core.sandbox_menu.enviar_menu_agentes', return_value={'success': True}) as menu:
            out = dispatch_sandbox_menu({
                'From': f'whatsapp:+{TEL}',
                'To': 'whatsapp:+14155238886',
                'Body': 'agentes',
            })
        self.assertEqual(out, 'handled')
        menu.assert_called()
