"""Export Excel/PDF de Portfolio y Glance ops."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import Cliente


@override_settings(SECURE_SSL_REDIRECT=False)
class OpsExportTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_user(
            username='ops-export',
            password='test-pass-123',
            is_staff=True,
        )
        self.client = Client()
        self.client.force_login(self.staff)
        self.org = Cliente.objects.create(
            nombre='ExportOrg',
            contacto_principal='E',
            email='export@test.com',
            telefono='573009990501',
            activo=True,
        )

    def test_portfolio_excel(self):
        resp = self.client.get(reverse('dashboard_unificado') + '?tab=portfolio&exportar=excel')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            resp['Content-Type'],
        )
        self.assertIn('eki_ops_portfolio_', resp['Content-Disposition'])
        self.assertTrue(resp.content[:2] == b'PK')

    def test_portfolio_pdf(self):
        resp = self.client.get(reverse('dashboard_unificado') + '?tab=portfolio&exportar=pdf')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        self.assertIn('eki_ops_portfolio_', resp['Content-Disposition'])
        self.assertTrue(resp.content.startswith(b'%PDF'))

    def test_glance_excel_y_pdf(self):
        base = reverse('dashboard_unificado') + f'?tab=portfolio&cliente={self.org.pk}&cargar=1'
        excel = self.client.get(base + '&exportar=excel')
        self.assertEqual(excel.status_code, 200)
        self.assertIn('eki_ops_glance_', excel['Content-Disposition'])
        pdf = self.client.get(base + '&exportar=pdf')
        self.assertEqual(pdf.status_code, 200)
        self.assertIn('eki_ops_glance_', pdf['Content-Disposition'])
        self.assertTrue(pdf.content.startswith(b'%PDF'))
