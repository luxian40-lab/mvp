"""Tests reenganche de inactivos y A/B (P4-full)."""
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase, override_settings
from django.utils import timezone

from core.campanas.reenganche_inactivos import (
    ejecutar,
    en_horario_silencio,
    plantilla_reenganche,
)
from core.models import Cliente, Estudiante, WhatsappLog
from core.tasks import reenganche_inactivos_diario

_BOG = ZoneInfo('America/Bogota')


class ReengancheInactivosTests(TestCase):
    def _estudiante_inactivo(self):
        cliente = Cliente.objects.create(
            nombre='C',
            contacto_principal='x',
            email='c@d.co',
            telefono='573011111111',
        )
        est = Estudiante.objects.create(
            nombre='Inactivo',
            cedula='7001',
            telefono='573022222222',
            cliente=cliente,
            activo=True,
        )
        est.wa_optin_fecha = timezone.now()
        est.save(update_fields=['wa_optin_fecha'])
        return est

    @override_settings(REENGANCHE_INACTIVOS_ENABLED=False)
    def test_flag_off_cero(self):
        self.assertEqual(ejecutar(), 0)
        self.assertEqual(reenganche_inactivos_diario(), 0)

    @override_settings(REENGANCHE_INACTIVOS_ENABLED=True, WA_HORARIO_SILENCIO='20:00-07:00')
    def test_horario_silencioso_omite(self):
        medianoche_bog = datetime(2026, 6, 1, 2, 0, tzinfo=_BOG)
        ahora = medianoche_bog.astimezone(timezone.get_current_timezone())
        self.assertTrue(en_horario_silencio(ahora))
        with patch('core.campanas.reenganche_inactivos.candidatos_inactivos') as mock_c:
            mock_c.return_value = []
            self.assertEqual(ejecutar(ahora=ahora), 0)

    @override_settings(
        REENGANCHE_INACTIVOS_ENABLED=True,
        WA_PROACTIVO_MAX_SEMANA=1,
        WA_HORARIO_SILENCIO='00:00-00:01',
        META_TEMPLATE_INACTIVOS_REENGANCHE='tpl_inactivos',
        REENGANCHE_INACTIVOS_LIMITE=10,
    )
    @patch('core.campanas.reenganche_inactivos.candidatos_inactivos')
    @patch('core.campanas.reenganche_meta.ventana_abierta', return_value=False)
    @patch('core.canal.sandbox_canal.enviar_meta_plantilla')
    def test_tope_semanal_corta(self, mock_tpl, _ventana, mock_cand):
        mock_tpl.return_value = {'success': True, 'mensaje_id': 'wamid.x'}
        est = self._estudiante_inactivo()
        mock_cand.return_value = [est]
        mediodia = datetime(2026, 6, 1, 12, 0, tzinfo=_BOG).astimezone(timezone.get_current_timezone())
        WhatsappLog.objects.create(
            telefono=est.telefono,
            mensaje='x',
            tipo='SENT',
            agente_usado='reenganche_inactivos',
            estudiante=est,
            fecha=timezone.now() - timedelta(days=1),
        )
        n = ejecutar(ahora=mediodia)
        self.assertEqual(n, 0)
        mock_tpl.assert_not_called()


class ReengancheABTests(TestCase):
    @override_settings(
        REENGANCHE_AB_ENABLED=False,
        META_TEMPLATE_INACTIVOS_REENGANCHE='unica',
    )
    def test_ab_off_plantilla_unica(self):
        self.assertEqual(plantilla_reenganche(42), 'unica')

    @override_settings(
        REENGANCHE_AB_ENABLED=True,
        META_TEMPLATE_INACTIVOS_REENGANCHE_A='tpl_a',
        META_TEMPLATE_INACTIVOS_REENGANCHE_B='tpl_b',
    )
    def test_ab_estable_por_hash(self):
        a = plantilla_reenganche(99)
        b = plantilla_reenganche(99)
        self.assertEqual(a, b)
        self.assertIn(a, {'tpl_a', 'tpl_b'})