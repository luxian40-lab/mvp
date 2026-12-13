"""P-hecho: oficio + municipio, sin texto y sin agregar."""
from unittest.mock import patch

from django.test import TestCase, override_settings

from core.analitica.agregado_territorial import agregados_habilitados
from core.analitica.senal_oficio import anotar_oficio_si_toca
from core.canal.sandbox_canal import salida_por_phone_id
from core.models import AlertaTerritorial, Estudiante, EventOutbox, SenalTerritorial

PHONE_L1 = '100000000000001'
PHONE_L2 = '100000000000002'
PHONE_L3 = '1477762615411333'

AJUSTES = dict(
    EKI_LINEAS_BD_ENABLED=False,
    META_LINEAS='',
    SANDBOX_WHATSAPP_PHONE_ID=PHONE_L1,
    WHATSAPP_PHONE_ID=PHONE_L1,
    BOT_COMERCIAL_SANDBOX_NUMBER='573011859158',
    WHATSAPP_PHONE_NUMBER_ID_2=PHONE_L2,
    WHATSAPP_NUMERO_2_E164='573009536193',
    EKI_LINEA_REGISTRO_PHONE_ID=PHONE_L3,
    EKI_LINEA_REGISTRO_E164='573019018929',
    EKI_LINEA_REGISTRO_WABA_ID='1560693046090506',
)


def _persona(telefono='573009990301', municipio='Medellín', departamento='Antioquia'):
    return Estudiante.objects.create(
        cedula='CC9010301',
        nombre='Ana Oficio',
        telefono=telefono,
        municipio=municipio,
        departamento=departamento,
    )


@override_settings(**AJUSTES, EKI_HECHO_OFICIO_ENABLED=False)
class SenalOficioApagadaTests(TestCase):
    def test_apagada_no_escribe(self):
        _persona()
        with salida_por_phone_id(PHONE_L1):
            self.assertFalse(anotar_oficio_si_toca(telefono='573009990301', oficio='coach'))
        self.assertEqual(SenalTerritorial.objects.count(), 0)


@override_settings(**AJUSTES, EKI_HECHO_OFICIO_ENABLED=True, EKI_IQ_RURAL_AGREGADOS_ENABLED=False)
class SenalOficioPrendidaTests(TestCase):
    def test_coach_en_l1_deja_oficio_y_municipio(self):
        _persona()
        with salida_por_phone_id(PHONE_L1):
            self.assertTrue(anotar_oficio_si_toca(telefono='573009990301', oficio='coach'))
        senal = SenalTerritorial.objects.get()
        self.assertEqual(senal.tipo, 'oficio.coach')
        self.assertEqual(senal.territory_id, '05001')
        self.assertEqual(senal.metadata.get('oficio'), 'coach')
        self.assertNotIn('telefono', senal.metadata)
        self.assertNotIn('mensaje', senal.metadata)
        hecho = EventOutbox.objects.get(event_type='oficio.coach')
        self.assertEqual(hecho.payload.get('oficio'), 'coach')
        self.assertNotIn('telefono', hecho.payload)
        self.assertNotIn('nombre', hecho.payload)
        self.assertFalse(agregados_habilitados())
        self.assertEqual(AlertaTerritorial.objects.count(), 0)

    def test_linea_2_no_anota(self):
        _persona(telefono='573009990302')
        with salida_por_phone_id(PHONE_L2):
            self.assertFalse(anotar_oficio_si_toca(telefono='573009990302', oficio='coach'))
        self.assertEqual(SenalTerritorial.objects.count(), 0)

    def test_linea_3_anota_coach(self):
        _persona(telefono='573009990303')
        with salida_por_phone_id(PHONE_L3):
            self.assertTrue(anotar_oficio_si_toca(telefono='573009990303', oficio='coach'))
        self.assertEqual(SenalTerritorial.objects.get().territory_id, '05001')

    def test_ventas_no_es_piloto(self):
        _persona(telefono='573009990304')
        with salida_por_phone_id(PHONE_L1):
            self.assertFalse(anotar_oficio_si_toca(telefono='573009990304', oficio='ventas'))
        self.assertEqual(SenalTerritorial.objects.count(), 0)

    def test_sin_municipio_no_inventa(self):
        _persona(telefono='573009990305', municipio='', departamento='')
        with salida_por_phone_id(PHONE_L1):
            self.assertFalse(anotar_oficio_si_toca(telefono='573009990305', oficio='nat'))
        self.assertEqual(SenalTerritorial.objects.count(), 0)


@override_settings(**AJUSTES, EKI_HECHO_OFICIO_ENABLED=True)
class FinalizarLlamaSenalTests(TestCase):
    @patch('core.lineas.principal.asesores._menu')
    @patch('core.canal.planes_linea.registrar_pregunta_asesor')
    @patch('core.agentes.sandbox_agentes._tope_asesor_mes', return_value=60)
    @patch('core.agentes.sandbox_agentes.respuestas_asesor_en_el_mes', return_value=1)
    @patch('core.lineas.principal.ficha_negocio.deja_pregunta_abierta', return_value=False)
    @patch('core.lineas.principal.ficha_negocio.remite_a_otro_asesor', return_value=False)
    @patch('core.agentes.conocimiento_agentes.capturar_sugerencia')
    def test_el_cierre_del_coach_deja_la_senal_sin_el_texto(
        self, _cap, _remite, _deja, _resp, _tope, _reg, menu,
    ):
        from core.lineas.principal.asesores import finalizar_turno_asesor_llm

        _persona(telefono='573009990306')
        with salida_por_phone_id(PHONE_L1):
            finalizar_turno_asesor_llm(
                telefono='573009990306',
                from_number='573011859158',
                agente='coach',
                body='la roya del cafe',
                texto='Revise la hoja.',
            )
        menu.return_value.enviar_texto_sandbox.assert_called_once()
        senal = SenalTerritorial.objects.get(tipo='oficio.coach')
        self.assertNotIn('roya', str(senal.metadata).lower())
        hecho = EventOutbox.objects.get(event_type='oficio.coach')
        self.assertNotIn('roya', str(hecho.payload).lower())

    @patch('core.bot_comercial.webhook._procesar_bot_comercial_twilio_webhook')
    @patch('core.sandbox_menu.dispatch_sandbox_menu', return_value='nat')
    @patch('core.canal.twilio_puerta.responder_aula_meta', return_value=False)
    def test_el_agronomo_en_meta_deja_la_senal_sin_el_texto(self, _aula, _ruta, _bot):
        from core.views.webhook_meta import _aplicar_sandbox_menu_cuerpo

        _persona(telefono='573009990307')
        with salida_por_phone_id(PHONE_L1):
            _aplicar_sandbox_menu_cuerpo({
                '_eki_proveedor': 'meta',
                'From': 'whatsapp:+573009990307',
                'Body': 'vi roya en el cafe',
            })
        senal = SenalTerritorial.objects.get(tipo='oficio.nat')
        self.assertEqual(senal.metadata.get('oficio'), 'nat')
        self.assertNotIn('roya', str(senal.metadata).lower())
        hecho = EventOutbox.objects.get(event_type='oficio.nat')
        self.assertNotIn('roya', str(hecho.payload).lower())
