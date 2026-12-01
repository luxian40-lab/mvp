"""Corte T5: reparar_turno_whatsapp clasifica en dry-run y usa la línea del último log."""
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from core.models import Cliente, Curso, Estudiante, ProgresoEstudiante, WhatsappLog

LINEA_1 = 'pid_linea_1'
LINEA_3 = 'pid_linea_3'
TEL = '573001234800'


@override_settings(
    WHATSAPP_PHONE_ID=LINEA_1,
    WHATSAPP_PHONE_NUMBER_ID_2='',
    EKI_LINEA_REGISTRO_PHONE_ID=LINEA_3,
    EKI_LINEA_REGISTRO_E164='573019018929',
    META_LINEAS='',
    EKI_LINEAS_BD_ENABLED=False,
)
class RepararTurnoTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nombre='Org T5', activo=True)
        self.curso = Curso.objects.create(
            nombre='Curso T5', descripcion='d', cliente=self.cliente, activo=True,
        )
        self.est = Estudiante.objects.create(
            cedula='T5_1',
            nombre='Alumno T5',
            telefono=TEL,
            cliente=self.cliente,
            activo=True,
            estado_chat='ACTIVO',
            estado_onboarding='completado',
            acepto_terminos=True,
        )
        ProgresoEstudiante.objects.create(estudiante=self.est, curso=self.curso)

    def _log(self, *, linea=LINEA_3, mensaje='hola', error='', estado='SENT'):
        return WhatsappLog.objects.create(
            telefono=TEL,
            mensaje=mensaje,
            tipo='SENT',
            estado=estado,
            error_codigo=error,
            phone_id=linea,
            estudiante=self.est,
            canal='meta',
        )

    def _correr(self, *args, confirmar=False):
        out, err = StringIO(), StringIO()
        opts = {'stdout': out, 'stderr': err}
        if confirmar:
            opts['confirmar'] = True
        call_command('reparar_turno_whatsapp', *args, **opts)
        return out.getvalue(), err.getvalue()

    def test_dry_run_clasifica_y_toma_phone_id_del_ultimo_log(self):
        self._log(linea=LINEA_1, mensaje='ok')
        self._log(linea=LINEA_3, mensaje='problema técnico momentáneo')

        texto, _ = self._correr(TEL)

        self.assertIn('causa=problema_tecnico', texto)
        self.assertIn(f'phone_id={LINEA_3}', texto)
        self.assertIn('dry-run: falta --confirmar', texto)
        self.assertNotIn(TEL, texto)

    def test_confirmar_usa_linea_del_log_no_hardcode(self):
        self._log(linea=LINEA_3, mensaje='ok')
        inbound_visto = {}

        def fake_menu(data):
            inbound_visto.update(data)
            WhatsappLog.objects.create(
                telefono=TEL,
                mensaje='clase',
                tipo='SENT',
                estado='SENT',
                phone_id=LINEA_3,
                estudiante=self.est,
                canal='meta',
            )
            return 'handled'

        with patch(
            'core.views.webhook_meta._aplicar_sandbox_menu',
            side_effect=fake_menu,
        ):
            texto, _ = self._correr(TEL, confirmar=True)

        self.assertEqual(inbound_visto.get('_eki_phone_number_id'), LINEA_3)
        self.assertIn('REPARADO', texto)
        self.assertIn(f'phone_id={LINEA_3}', texto)

    def test_phone_id_forzado_invalido_falla(self):
        with self.assertRaises(CommandError):
            call_command(
                'reparar_turno_whatsapp',
                TEL,
                phone_id='no_existe',
                stdout=StringIO(),
                stderr=StringIO(),
            )
