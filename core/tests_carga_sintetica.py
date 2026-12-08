"""Tests org de carga sintética y bloqueo Sender (P4-full)."""
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings

from core.carga.sintetica import cliente_es_carga_sintetica
from core.lineas.sender import MetaSender
from core.models import Cliente, Estudiante


class CargaSinteticaTests(TestCase):
    def test_comando_crea_org_marcada(self):
        call_command('crear_org_prueba_carga', estudiantes=3, prefijo='57399')
        cliente = Cliente.objects.get(nit='900888001-0')
        self.assertTrue(cliente_es_carga_sintetica(cliente))
        self.assertEqual(Estudiante.objects.filter(cliente=cliente).count(), 3)

    @override_settings(EKI_ENTORNO_CARGA=False)
    @patch('core.lineas.sender.MetaSender._con_outbox')
    def test_sender_rechaza_fuera_entorno_carga(self, mock_outbox):
        call_command('crear_org_prueba_carga', estudiantes=1, prefijo='57399')
        est = Estudiante.objects.filter(cliente__nit='900888001-0').first()
        sender = MetaSender('phone-test')
        out = sender.texto(est.telefono, 'hola')
        self.assertFalse(out.get('success'))
        self.assertEqual(out.get('response'), 'carga_sintetica_bloqueada')
        mock_outbox.assert_not_called()

    @override_settings(EKI_ENTORNO_CARGA=True)
    @patch('core.lineas.sender.MetaSender._con_outbox')
    def test_sender_permite_en_entorno_carga(self, mock_outbox):
        mock_outbox.return_value = {'success': True}
        call_command('crear_org_prueba_carga', estudiantes=1, prefijo='57398')
        est = Estudiante.objects.filter(cliente__nit='900888001-0').first()
        sender = MetaSender('phone-test')
        sender.texto(est.telefono, 'hola')
        mock_outbox.assert_called_once()