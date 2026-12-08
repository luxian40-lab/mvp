"""Tests sincronización de calidad/tier del número Meta (P4-full)."""
from unittest.mock import patch

from django.test import TestCase, override_settings

from core.canal.models_p4_wa import NumeroWAEstado
from core.canal.numero_wa_sync import sincronizar_todos
from core.tasks import sincronizar_numero_wa_estado


@override_settings(
    WHATSAPP_TOKEN='tok-test',
    WHATSAPP_PHONE_ID='1001',
    WHATSAPP_API_VERSION='v19.0',
)
class NumeroWAEstadoSyncTests(TestCase):
    @override_settings(EKI_NUMERO_WA_ESTADO_ENABLED=False)
    @patch('core.canal.numero_wa_sync.requests.get')
    def test_flag_off_no_llama_graph(self, mock_get):
        out = sincronizar_numero_wa_estado()
        self.assertEqual(out['leidos'], 0)
        mock_get.assert_not_called()

    @override_settings(EKI_NUMERO_WA_ESTADO_ENABLED=True)
    @patch('core.canal.numero_wa_sync.leer_estado_graph')
    def test_flag_on_guarda_green(self, mock_leer):
        mock_leer.return_value = {'calidad': 'GREEN', 'tier': 'TIER_1K'}
        out = sincronizar_todos()
        self.assertEqual(out['leidos'], 1)
        fila = NumeroWAEstado.objects.get(phone_id='1001')
        self.assertEqual(fila.calidad, 'GREEN')
        self.assertEqual(fila.tier, 'TIER_1K')

    @override_settings(
        EKI_NUMERO_WA_ESTADO_ENABLED=True,
        EKI_PAUSA_CAMPANA_CALIDAD_ROJA=False,
    )
    @patch('core.campanas.campana_meta_ritmo.pausar_campanas_por_linea')
    @patch('core.canal.numero_wa_sync.leer_estado_graph')
    def test_red_no_pausa_si_flag_pausa_off(self, mock_leer, mock_pausar):
        mock_leer.return_value = {'calidad': 'RED', 'tier': 'TIER_250'}
        sincronizar_todos()
        mock_pausar.assert_not_called()
        fila = NumeroWAEstado.objects.get(phone_id='1001')
        self.assertEqual(fila.calidad, 'RED')