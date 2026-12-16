from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from core.admin_vistas.views_sistema_conservacion import sistema_conservacion_view
from core.analitica.cifra_cierre import cifra_cierre_curso
from core.models import Certificado, Curso, Estudiante, ProgresoEstudiante, WhatsappLog

_CIFRA = {
    'dias': 7,
    'cursos_completos': 4,
    'diplomas_emitidos': 2,
    'archivos': 5,
    'archivos_llegaron': 3,
    'archivos_no_llegaron': 1,
    'archivos_sin_confirmacion': 1,
}


class SistemaConservacionTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_anonimo_no_entra(self):
        request = self.factory.get('/admin/sistema/conservacion/')
        request.user = AnonymousUser()
        response = sistema_conservacion_view(request)
        self.assertEqual(response.status_code, 302)

    @override_settings(LOG_RETENCION_DIAS=0)
    @patch(
        'core.admin_vistas.views_sistema_conservacion.cifra_cierre_curso',
        return_value=_CIFRA,
    )
    def test_staff_ve_senales_y_conservacion_sin_analitica(self, _cifra):
        request = self.factory.get('/admin/sistema/conservacion/')
        request.user = User(username='ops_conservacion', is_staff=True, is_active=True)
        response = sistema_conservacion_view(request)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Señales y conservación')
        self.assertContains(response, '/admin/territorio-alertas/')
        self.assertContains(response, 'En cero no se anonimiza')
        self.assertContains(response, 'Cursos marcados completos: 4')
        self.assertContains(response, 'Diplomas emitidos: 2')
        self.assertContains(response, 'Llegaron: 3')
        self.assertContains(response, 'No llegaron: 1')
        self.assertContains(response, 'Sin confirmación de WhatsApp: 1')
        self.assertNotContains(response, '/admin/dashboard/')


class CifraCierreTests(TestCase):
    def setUp(self):
        self.curso = Curso.objects.create(nombre='Curso cifra', descripcion='d')
        self.est = Estudiante.objects.create(
            cedula='88001133',
            nombre='Cifra Cierre',
            telefono='573009988002',
        )
    def _log(self, mensaje, estado, *, dias_atras=0):
        log = WhatsappLog.objects.create(
            telefono='573009988002',
            mensaje=mensaje,
            tipo='SENT',
            estado=estado,
        )
        if dias_atras:
            log.fecha = timezone.now() - timedelta(days=dias_atras)
            log.save(update_fields=['fecha'])
        return log

    def test_separa_completo_diploma_y_archivo(self):
        antes = cifra_cierre_curso(dias=7)
        ProgresoEstudiante.objects.create(
            estudiante=self.est,
            curso=self.curso,
            completado=True,
        )
        Certificado.objects.create(
            estudiante=self.est,
            curso=self.curso,
            fecha_inicio=timezone.localdate(),
            emitido=True,
        )
        Certificado.objects.create(
            estudiante=self.est,
            curso=Curso.objects.create(nombre='Curso cifra sin emitir', descripcion='d'),
            fecha_inicio=timezone.localdate(),
            emitido=False,
        )
        self._log('Clase [MEDIA:https://ejemplo.test/a.mp4]', 'delivered')
        self._log('Clase [MEDIA:https://ejemplo.test/b.mp4]', 'FAILED')
        self._log('Clase [MEDIA:https://ejemplo.test/c.mp4]', 'SENT')
        self._log('Solo texto', 'DELIVERED')
        self._log('Viejo [MEDIA:https://ejemplo.test/d.mp4]', 'READ', dias_atras=8)

        cifra = cifra_cierre_curso(dias=7)
        self.assertEqual(cifra['cursos_completos'] - antes['cursos_completos'], 1)
        self.assertEqual(cifra['diplomas_emitidos'] - antes['diplomas_emitidos'], 1)
        self.assertEqual(cifra['archivos_llegaron'] - antes['archivos_llegaron'], 1)
        self.assertEqual(cifra['archivos_no_llegaron'] - antes['archivos_no_llegaron'], 1)
        self.assertEqual(cifra['archivos_sin_confirmacion'] - antes['archivos_sin_confirmacion'], 1)
        self.assertEqual(cifra['archivos'] - antes['archivos'], 3)
