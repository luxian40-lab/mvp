"""Tests: generar_datos_volumen (solo base local de prueba, tope 5000)."""

from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from core.models import Cliente, Estudiante, EstudianteEventoAprendizaje, WhatsappLog


class GenerarDatosVolumenTests(TestCase):
    def setUp(self):
        cli = Cliente.objects.create(
            nombre='Vol',
            contacto_principal='V',
            email='vol@test.com',
            telefono='573001111001',
            activo=True,
        )
        Estudiante.objects.create(
            cedula='vol1',
            nombre='Vol Uno',
            telefono='573001111002',
            cliente=cli,
            estado_chat='ACTIVO',
        )

    def test_rechaza_si_nombre_db_sin_test(self):
        with patch.dict(
            'django.conf.settings.DATABASES',
            {'default': {'NAME': 'eki_prod', 'HOST': 'localhost', 'ENGINE': 'django.db.backends.postgresql'}},
            clear=False,
        ):
            with self.assertRaises(CommandError) as ctx:
                call_command('generar_datos_volumen', '--logs', '10', stdout=StringIO())
        self.assertIn('test', str(ctx.exception).lower())

    def test_rechaza_host_remoto(self):
        with patch.dict(
            'django.conf.settings.DATABASES',
            {'default': {'NAME': 'eki_test', 'HOST': 'db.example.com', 'ENGINE': 'django.db.backends.postgresql'}},
            clear=False,
        ):
            with self.assertRaises(CommandError):
                call_command('generar_datos_volumen', '--logs', '10', stdout=StringIO())

    @override_settings(DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': 'eki_test',
            'HOST': 'localhost',
            'USER': 'postgres',
            'PASSWORD': 'postgres',
            'PORT': '5433',
        },
    })
    def test_tope_5000_logs(self):
        antes = WhatsappLog.objects.count()
        out = StringIO()
        call_command('generar_datos_volumen', '--logs', '6000', stdout=out)
        self.assertEqual(WhatsappLog.objects.count() - antes, 5000)
        self.assertIn('whatsapplog+=5000', out.getvalue())

    @override_settings(DATABASES={
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': 'eki_test',
            'HOST': 'localhost',
            'USER': 'postgres',
            'PASSWORD': 'postgres',
            'PORT': '5433',
        },
    })
    def test_inserta_eventos(self):
        antes = EstudianteEventoAprendizaje.objects.count()
        call_command('generar_datos_volumen', '--eventos', '100', stdout=StringIO())
        self.assertEqual(EstudianteEventoAprendizaje.objects.count() - antes, 100)