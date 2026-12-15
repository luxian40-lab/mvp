from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory, SimpleTestCase, override_settings

from core.admin_vistas.views_sistema_conservacion import sistema_conservacion_view


class SistemaConservacionTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_anonimo_no_entra(self):
        request = self.factory.get('/admin/sistema/conservacion/')
        request.user = AnonymousUser()
        response = sistema_conservacion_view(request)
        self.assertEqual(response.status_code, 302)

    @override_settings(LOG_RETENCION_DIAS=0)
    def test_staff_ve_senales_y_conservacion_sin_analitica(self):
        request = self.factory.get('/admin/sistema/conservacion/')
        request.user = User(username='ops_conservacion', is_staff=True, is_active=True)
        response = sistema_conservacion_view(request)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Señales y conservación')
        self.assertContains(response, '/admin/territorio-alertas/')
        self.assertContains(response, 'En cero no se anonimiza')
        self.assertNotContains(response, '/admin/dashboard/')
