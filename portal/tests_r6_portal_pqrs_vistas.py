"""PQRS vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_pqrs


class PqrsMismoObjetoTests(SimpleTestCase):
    def test_vistas_pqrs_son_el_mismo_objeto(self):
        self.assertIs(views.pqrs_lista, views_pqrs.pqrs_lista)
        self.assertIs(views.pqrs_detalle, views_pqrs.pqrs_detalle)
        self.assertIs(views.faq_organizacion_lista, views_pqrs.faq_organizacion_lista)

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_pqrs'), '/portal/pqrs/')
        self.assertEqual(reverse('portal_pqrs_detalle', args=[3]), '/portal/pqrs/3/')
        self.assertEqual(reverse('portal_faq_organizacion'), '/portal/faq-organizacion/')
