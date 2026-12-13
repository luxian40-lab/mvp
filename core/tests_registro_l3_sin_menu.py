"""Corte L3: tras el Flow AgriCapital, menú vs oferta de cursos."""
import json
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from core.canal.sandbox_canal import salida_por_phone_id
from core.lineas.registro_guardar import responder_registro
from core.models import Cliente, Curso, Estudiante
from formulario.flow_gei import MARCA_FLOW

PHONE = '1477762615411333'
AGRI_ID = 26

AJUSTES = dict(
    EKI_LINEA_REGISTRO_PHONE_ID=PHONE,
    EKI_LINEA_REGISTRO_E164='573019018929',
    EKI_LINEA_REGISTRO_WABA_ID='1560693046090506',
    EKI_LINEA_REGISTRO_FLOW_ID='1644555950738838',
    SANDBOX_WHATSAPP_PHONE_ID='111',
    WHATSAPP_PHONE_ID='111',
    BOT_COMERCIAL_SANDBOX_NUMBER='573000000001',
    WHATSAPP_PHONE_NUMBER_ID_2='222',
    WHATSAPP_NUMERO_2_E164='573009536193',
    META_LINEAS='',
    EKI_LINEAS_BD_ENABLED=False,
    EKI_AGRICAPITAL_CLIENTE_ID=str(AGRI_ID),
)


def _flow(cedula='1099260001'):
    return MARCA_FLOW + json.dumps({
        'flow_token': f'registro-C{AGRI_ID}',
        'habeas': True,
        'nombre': 'Ana Ruiz',
        'cedula': cedula,
        'municipio': 'Andes',
    })


@override_settings(**AJUSTES, EKI_L3_SIN_MENU_TRAS_REGISTRO=False)
class TrasRegistroAgriFlagOffTests(TestCase):
    @patch('core.sandbox_menu.enviar_menu_sandbox')
    @patch('core.sandbox_menu.enviar_menu_agentes')
    @patch('core.lineas.envio.enviar_meta_carrusel')
    @patch('core.lineas.envio.enviar_meta_botones')
    @patch('core.lineas.envio.enviar_meta_lista')
    @patch('core.sandbox_menu.enviar_texto_sandbox')
    @patch('core.sandbox_menu._get_or_create_sesion')
    def test_listo_manda_menu_y_no_carrusel_en_el_mismo_turno(
        self, sesion, texto, lista, boton, carrusel, agentes, menu,
    ):
        sesion.return_value.habeas_aceptado = False
        Cliente.objects.create(
            id=AGRI_ID,
            nombre='AgriCapital',
            contacto_principal='Ana',
            email='agri-l3@test.com',
            telefono='573001110026',
            activo=True,
            fecha_fin_suscripcion=timezone.localdate() + timedelta(days=30),
        )
        Curso.objects.create(
            nombre='Suelos',
            descripcion='Desc',
            cliente_id=AGRI_ID,
            activo=True,
        )
        with salida_por_phone_id(PHONE):
            self.assertEqual(
                responder_registro('573009992601', _flow()),
                'handled',
            )
        est = Estudiante.objects.get(telefono='573009992601')
        self.assertEqual(est.cliente_id, AGRI_ID)
        texto.assert_called_once()
        self.assertTrue(texto.call_args.args[2].startswith('Listo'))
        menu.assert_called_once()
        agentes.assert_not_called()
        carrusel.assert_not_called()
        boton.assert_not_called()
        lista.assert_not_called()


@override_settings(**AJUSTES, EKI_L3_SIN_MENU_TRAS_REGISTRO=True)
class TrasRegistroAgriFlagOnTests(TestCase):
    @patch('core.sandbox_menu.enviar_menu_sandbox')
    @patch('core.sandbox_menu.enviar_menu_agentes')
    @patch('core.lineas.envio.enviar_meta_carrusel', return_value={'success': True})
    @patch('core.lineas.envio.enviar_meta_botones')
    @patch('core.lineas.envio.enviar_meta_lista')
    @patch('core.sandbox_menu.enviar_texto_sandbox')
    @patch('core.sandbox_menu._get_or_create_sesion')
    def test_listo_sin_menu_ni_oficios_si_oferta_cursos(
        self, sesion, texto, lista, boton, carrusel, agentes, menu,
    ):
        sesion.return_value.habeas_aceptado = False
        cliente = Cliente.objects.create(
            id=AGRI_ID,
            nombre='AgriCapital',
            contacto_principal='Ana',
            email='agri-l3-on@test.com',
            telefono='573001110027',
            activo=True,
            fecha_fin_suscripcion=timezone.localdate() + timedelta(days=30),
        )
        cliente.cursos_whatsapp.add(
            Curso.objects.create(
                nombre='Suelos A',
                descripcion='A',
                cliente=cliente,
                activo=True,
            ),
            Curso.objects.create(
                nombre='Suelos B',
                descripcion='B',
                cliente=cliente,
                activo=True,
            ),
        )
        with salida_por_phone_id(PHONE):
            self.assertEqual(
                responder_registro('573009992602', _flow(cedula='1099260002')),
                'handled',
            )
        texto.assert_called_once()
        self.assertTrue(texto.call_args.args[2].startswith('Listo'))
        menu.assert_not_called()
        agentes.assert_not_called()
        ofertas = carrusel.call_count + boton.call_count + lista.call_count
        self.assertEqual(ofertas, 1)