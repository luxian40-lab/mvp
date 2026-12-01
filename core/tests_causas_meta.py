"""Gate T6: causas_meta --dias N cuenta errores sin teléfonos."""
from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.models import WhatsappLog

TEL = '+573001119999'
LINEA = 'pid_causas'


class CausasMetaTests(TestCase):
    def setUp(self):
        self.ahora = timezone.now()

    def _envio(self, *, codigo, linea=LINEA, hace=timedelta(days=1)):
        reg = WhatsappLog.objects.create(
            telefono=TEL,
            mensaje='x',
            tipo='SENT',
            estado='FAILED',
            error_codigo=codigo,
            phone_id=linea,
            canal='meta',
        )
        WhatsappLog.objects.filter(pk=reg.pk).update(fecha=self.ahora - hace)
        return reg

    def test_cuenta_por_linea_y_codigo(self):
        self._envio(codigo='131047')
        self._envio(codigo='131047')
        self._envio(codigo='131049')
        out = StringIO()
        call_command('causas_meta', dias=30, stdout=out)
        texto = out.getvalue()
        self.assertIn(f'linea={LINEA} codigo=131047 n=2', texto)
        self.assertIn(f'linea={LINEA} codigo=131049 n=1', texto)
        self.assertIn('total=3', texto)
        self.assertNotIn(TEL, texto)
        self.assertNotIn(TEL.lstrip('+'), texto)

    def test_respeta_ventana_de_dias(self):
        self._envio(codigo='131047', hace=timedelta(days=40))
        out = StringIO()
        call_command('causas_meta', dias=30, stdout=out)
        self.assertIn('total=0', out.getvalue())
