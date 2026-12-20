"""El admin y la app no comparten puerta. La tabla de usuarios sigue siendo una."""
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from core.models import Cliente
from portal.models import PortalUsuario
from studio.cuenta_service import registrar_cuenta_aula


@override_settings(SECURE_SSL_REDIRECT=False)
class AccesoCuentasTests(TestCase):
    def setUp(self):
        self.http = Client()
        self.org = Cliente.objects.create(
            nombre='Org Acceso',
            contacto_principal='A',
            email='acc@test.com',
            telefono='573001110099',
            activo=True,
            fecha_fin_suscripcion='2099-12-31',
        )

    def test_staff_sin_ficha_entra_al_admin(self):
        User.objects.create_user('ops', 'ops@t.com', 'pass1234', is_staff=True)
        self.assertTrue(self.http.login(username='ops', password='pass1234'))
        r = self.http.get('/admin/')
        self.assertEqual(r.status_code, 200)

    def test_portal_con_staff_no_entra_al_admin(self):
        user = User.objects.create_user('coord', 'c@t.com', 'pass1234', is_staff=True)
        PortalUsuario.objects.create(user=user, organizacion=self.org, rol='admin')
        self.http.login(username='coord', password='pass1234')
        r = self.http.get('/admin/')
        self.assertIn(r.status_code, (302, 301))
        self.assertIn('/admin/login', r['Location'])

    def test_studio_con_staff_no_entra_al_admin(self):
        cuenta, err = registrar_cuenta_aula(
            email='aula@test.com', password='pass1234', nombre='Aula',
        )
        self.assertIsNone(err)
        cuenta.user.is_staff = True
        cuenta.user.save(update_fields=['is_staff'])
        self.http.login(username='aula@test.com', password='pass1234')
        r = self.http.get('/admin/')
        self.assertIn(r.status_code, (302, 301))
        self.assertIn('/admin/login', r['Location'])

    def test_staff_no_entra_al_portal(self):
        user = User.objects.create_user('ops2', 'o2@t.com', 'pass1234', is_staff=True)
        PortalUsuario.objects.create(user=user, organizacion=self.org, rol='admin')
        r = self.http.post('/portal/login/', {'username': 'ops2', 'password': 'pass1234'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'admin.eki.technology')
        self.assertIsNone(self.http.session.get('portal_usuario_id'))

    def test_coordinador_sin_staff_entra_al_portal(self):
        user = User.objects.create_user('coord2', 'c2@t.com', 'pass1234')
        PortalUsuario.objects.create(user=user, organizacion=self.org, rol='admin')
        r = self.http.post('/portal/login/', {'username': 'coord2', 'password': 'pass1234'})
        self.assertEqual(r.status_code, 302)
