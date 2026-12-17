"""El inicio del portal vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_dashboard


class DashboardMismoObjetoTests(SimpleTestCase):
    def test_el_inicio_es_el_mismo_objeto(self):
        self.assertIs(views.dashboard, views_dashboard.dashboard)

    def test_la_ruta_sigue_viva(self):
        self.assertEqual(reverse('portal_dashboard'), '/portal/dashboard/')
        self.assertEqual(reverse('portal_login'), '/portal/login/')
