"""Tests: anonimizar_logs_viejos y LOG_RETENCION_DIAS."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from core.models import Cliente, Estudiante, WhatsappLog


class AnonimizarLogsViejosTests(TestCase):
    def setUp(self):
        cli = Cliente.objects.create(
            nombre='Ret',
            contacto_principal='R',
            email='ret@test.com',
            telefono='573002222001',
            activo=True,
        )
        est = Estudiante.objects.create(
            cedula='ret1',
            nombre='Ret Uno',
            telefono='573002222002',
            cliente=cli,
            estado_chat='ACTIVO',
        )
        viejo = timezone.now() - timedelta(days=400)
        reciente = timezone.now() - timedelta(days=1)
        WhatsappLog.objects.create(
            telefono=est.telefono,
            mensaje='secreto viejo',
            estado='DELIVERED',
            tipo='INCOMING',
            canal='meta',
            fecha=viejo,
            estudiante=est,
        )
        WhatsappLog.objects.create(
            telefono=est.telefono,
            mensaje='secreto nuevo',
            estado='DELIVERED',
            tipo='INCOMING',
            canal='meta',
            fecha=reciente,
            estudiante=est,
        )

    @override_settings(LOG_RETENCION_DIAS=0)
    def test_cero_no_toca(self):
        out = StringIO()
        call_command('anonimizar_logs_viejos', stdout=out)
        self.assertEqual(WhatsappLog.objects.exclude(mensaje='').count(), 2)
        self.assertIn('sin cambios', out.getvalue())

    @override_settings(LOG_RETENCION_DIAS=180)
    def test_anonimiza_solo_viejos(self):
        call_command('anonimizar_logs_viejos', stdout=StringIO())
        viejo = WhatsappLog.objects.get(mensaje='')
        nuevo = WhatsappLog.objects.get(mensaje='secreto nuevo')
        self.assertEqual(viejo.telefono, '573002222002')
        self.assertEqual(viejo.tipo, 'INCOMING')
        self.assertEqual(viejo.estado, 'DELIVERED')
        self.assertIsNotNone(viejo.fecha)
        self.assertEqual(nuevo.mensaje, 'secreto nuevo')