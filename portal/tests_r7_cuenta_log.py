"""Suscripción y perfil anotan el error y siguen mostrando la pantalla."""
from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from core.models import Cliente
from portal.middleware import PORTAL_SESSION_KEY
from portal.models import PortalUsuario


@override_settings(SECURE_SSL_REDIRECT=False)
class CuentaNoSeCaeTests(TestCase):
    def setUp(self):
        self.org = Cliente.objects.create(
            nombre='Org Cuenta',
            contacto_principal='Ana',
            email='cuenta@test.com',
            telefono='573009990001',
            activo=True,
            fecha_fin_suscripcion=date.today() + timedelta(days=10),
            cupos_portal=5,
        )
        user = User.objects.create_user('cuenta_admin', password='pass1234')
        self.pu = PortalUsuario.objects.create(
            user=user,
            organizacion=self.org,
            rol='admin',
            debe_cambiar_credenciales=False,
        )
        self.http = Client()
        session = self.http.session
        session[PORTAL_SESSION_KEY] = self.pu.pk
        session.save()

    @patch(
        'core.curso.media_entrega.metricas_media_cliente',
        side_effect=RuntimeError('media'),
    )
    def test_suscripcion_sigue_si_las_metricas_fallan(self, _media):
        with self.assertLogs('portal.views_cuenta', level='ERROR') as logs:
            r = self.http.get('/portal/suscripcion/')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(any('portal_suscripcion_media' in linea for linea in logs.output))

    def test_perfil_sigue_si_el_branding_falla(self):
        with patch('core.models.Cliente.save', side_effect=RuntimeError('branding')):
            with self.assertLogs('portal.views_cuenta', level='ERROR') as logs:
                r = self.http.post('/portal/perfil/', {'portal_subtitulo': 'Nuevo'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'No se pudo guardar el branding')
        self.assertTrue(any('portal_perfil_branding' in linea for linea in logs.output))
