"""Corte M2: 131042 / 190 pausan campañas de esa línea (phone_id), no siguen quemando."""
from django.test import TestCase, override_settings

from core.campanas.campana_meta_ritmo import pausar_campanas_por_linea
from core.campanas.models_campana_meta import CampanaMeta, PlantillaMeta
from core.canal.meta_estados import aplicar_statuses
from core.models import Cliente, WhatsappLog

LINEA_A = 'pid_linea_a'
LINEA_B = 'pid_linea_b'


@override_settings(
    META_ERROR_ACCIONES={
        '131042': 'pausar_cuenta',
        '190': 'token_invalido',
        '131047': 'ventana_cerrada',
    },
)
class PausaCampanaPorLineaTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nombre='Org M2', activo=True)
        self.plantilla = PlantillaMeta.objects.create(
            nombre_interno='Aviso M2',
            meta_name='aviso_m2',
            categoria='UTILITY',
            idioma='es',
            cuerpo='Hola',
            estado='APPROVED',
        )
        self.camp_a = CampanaMeta.objects.create(
            nombre='Camp A',
            cliente=self.cliente,
            plantilla=self.plantilla,
            phone_number_id=LINEA_A,
            pausada=False,
            ejecutada=False,
        )
        self.camp_b = CampanaMeta.objects.create(
            nombre='Camp B',
            cliente=self.cliente,
            plantilla=self.plantilla,
            phone_number_id=LINEA_B,
            pausada=False,
            ejecutada=False,
        )

    def test_helper_pausa_solo_esa_linea(self):
        n = pausar_campanas_por_linea(LINEA_A, 'pausar_cuenta')
        self.assertEqual(n, 1)
        self.camp_a.refresh_from_db()
        self.camp_b.refresh_from_db()
        self.assertTrue(self.camp_a.pausada)
        self.assertEqual(self.camp_a.pausa_motivo, 'pausar_cuenta')
        self.assertFalse(self.camp_b.pausada)

    def test_status_131042_pausa_campanas_de_la_linea_del_log(self):
        WhatsappLog.objects.create(
            telefono='573009990001',
            mensaje_id='wamid.m2.billing',
            tipo='SENT',
            canal='meta',
            estado='sent',
            mensaje='plantilla',
            phone_id=LINEA_A,
        )
        aplicar_statuses([{
            'id': 'wamid.m2.billing',
            'status': 'failed',
            'timestamp': '1',
            'errors': [{'code': 131042, 'title': 'Business eligibility payment issue'}],
        }])
        self.camp_a.refresh_from_db()
        self.camp_b.refresh_from_db()
        self.assertTrue(self.camp_a.pausada)
        self.assertEqual(self.camp_a.pausa_motivo, 'pausar_cuenta')
        self.assertFalse(self.camp_b.pausada)

    def test_status_190_pausa_campanas_de_la_linea(self):
        WhatsappLog.objects.create(
            telefono='573009990002',
            mensaje_id='wamid.m2.token',
            tipo='SENT',
            canal='meta',
            estado='sent',
            mensaje='plantilla',
            phone_id=LINEA_B,
        )
        aplicar_statuses([{
            'id': 'wamid.m2.token',
            'status': 'failed',
            'timestamp': '2',
            'errors': [{'code': 190, 'title': 'Invalid OAuth access token'}],
        }])
        self.camp_b.refresh_from_db()
        self.camp_a.refresh_from_db()
        self.assertTrue(self.camp_b.pausada)
        self.assertIn(self.camp_b.pausa_motivo, ('token_invalido', '190'))
        self.assertFalse(self.camp_a.pausada)

    def test_131047_no_pausa_campanas(self):
        WhatsappLog.objects.create(
            telefono='573009990003',
            mensaje_id='wamid.m2.ventana',
            tipo='SENT',
            canal='meta',
            estado='sent',
            mensaje='texto',
            phone_id=LINEA_A,
        )
        aplicar_statuses([{
            'id': 'wamid.m2.ventana',
            'status': 'failed',
            'timestamp': '3',
            'errors': [{'code': 131047, 'title': 'Re-engagement message'}],
        }])
        self.camp_a.refresh_from_db()
        self.assertFalse(self.camp_a.pausada)
