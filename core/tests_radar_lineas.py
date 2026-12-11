"""Radar de líneas (T3): errores P0 de Meta por línea, sin teléfonos en la salida."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.management.commands.radar_lineas import p0_por_linea
from core.models import WhatsappLog

LINEA_1 = 'pid_linea_1'
LINEA_3 = 'pid_linea_3'
TEL = '+573001234567'


class RadarP0Base(TestCase):
    def setUp(self):
        self.ahora = timezone.now()

    def envio(self, *, linea, codigo='', hace=timedelta(hours=1), tipo='SENT', telefono=TEL):
        registro = WhatsappLog.objects.create(
            telefono=telefono,
            mensaje='texto',
            tipo=tipo,
            estado='FAILED' if codigo else 'SENT',
            error_codigo=codigo,
            phone_id=linea,
            canal='meta',
        )
        WhatsappLog.objects.filter(pk=registro.pk).update(fecha=self.ahora - hace)
        return registro

    def desde(self):
        return self.ahora - timedelta(hours=24)


class P0PorLineaTests(RadarP0Base):
    def test_agrupa_p0_por_linea_y_codigo(self):
        self.envio(linea=LINEA_1, codigo='131047')
        self.envio(linea=LINEA_1, codigo='131047')
        self.envio(linea=LINEA_1, codigo='131049')
        self.envio(linea=LINEA_3, codigo='131047')

        por_linea, sin_linea = p0_por_linea(self.desde())

        self.assertEqual(por_linea, {LINEA_1: {'131047': 2, '131049': 1}, LINEA_3: {'131047': 1}})
        self.assertEqual(sin_linea, {})

    def test_ignora_codigos_fuera_de_la_lista_p0(self):
        # 132001 (plantilla) y 131026 (no reintentar, fuera de P0) no cuentan.
        self.envio(linea=LINEA_1, codigo='132001')
        self.envio(linea=LINEA_1, codigo='131026')
        self.envio(linea=LINEA_1)

        por_linea, sin_linea = p0_por_linea(self.desde())

        self.assertEqual(por_linea, {})
        self.assertEqual(sin_linea, {})

    def test_error_sin_phone_id_va_a_sin_linea(self):
        self.envio(linea='', codigo='131047')

        por_linea, sin_linea = p0_por_linea(self.desde())

        self.assertEqual(por_linea, {})
        self.assertEqual(sin_linea, {'131047': 1})

    def test_ignora_fuera_de_ventana_y_entrantes(self):
        self.envio(linea=LINEA_1, codigo='131047', hace=timedelta(hours=25))
        self.envio(linea=LINEA_1, codigo='131047', tipo='INCOMING')

        por_linea, sin_linea = p0_por_linea(self.desde())

        self.assertEqual(por_linea, {})
        self.assertEqual(sin_linea, {})


class RadarComandoTests(RadarP0Base):
    def correr(self):
        salida = StringIO()
        call_command('radar_lineas', stdout=salida)
        return salida.getvalue()

    def test_salida_incluye_p0_por_linea(self):
        self.envio(linea=LINEA_3, codigo='131047')
        self.envio(linea=LINEA_3, codigo='131049')

        texto = self.correr()

        self.assertIn(f'p0_linea={LINEA_3} total=2 codigos=131047:1,131049:1', texto)
        self.assertTrue(texto.startswith('ROJO'))
        self.assertIn('remedio codigo=131047 ->', texto)
        self.assertIn('plantilla Utility', texto)

    def test_132001_menciona_plantilla_y_131047_sigue_en_ventana(self):
        self.envio(linea=LINEA_1, codigo='132001')
        self.envio(linea=LINEA_1, codigo='131047')

        texto = self.correr()
        lineas = texto.splitlines()

        self.assertTrue(texto.startswith('ROJO'))
        self.assertNotIn(TEL, texto)
        self.assertNotIn(TEL.lstrip('+'), texto)
        remedio_plantilla = next(l for l in lineas if l.startswith('remedio codigo=132001'))
        remedio_ventana = next(l for l in lineas if l.startswith('remedio codigo=131047'))
        self.assertIn('plantilla', remedio_plantilla.lower())
        self.assertIn('ventana', remedio_ventana.lower())

    def test_salida_sin_linea_y_sin_errores(self):
        self.envio(linea='', codigo='131053')

        texto = self.correr()
        self.assertIn('p0_sin_linea total=1 codigos=131053:1', texto)

        WhatsappLog.objects.all().delete()
        self.assertNotIn('p0_', self.correr())

    def test_salida_no_imprime_telefonos(self):
        self.envio(linea=LINEA_1, codigo='131047')

        self.assertNotIn(TEL, self.correr())
        self.assertNotIn(TEL.lstrip('+'), self.correr())

    def test_primeras_lineas_no_cambian(self):
        texto = self.correr()
        primera = texto.splitlines()[0]
        self.assertIn(primera, ('VERDE', 'AMARILLO', 'ROJO'))
        self.assertIn('media_twilio_24h=0', texto)
        self.assertIn('detractores_7d=0', texto)
