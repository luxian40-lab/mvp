"""Cobertura vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_cobertura


class CoberturaMismoObjetoTests(SimpleTestCase):
    def test_vistas_cobertura_son_el_mismo_objeto(self):
        self.assertIs(views.portal_cobertura, views_cobertura.portal_cobertura)
        self.assertIs(views.portal_cobertura_api, views_cobertura.portal_cobertura_api)
        self.assertIs(
            views.portal_cobertura_geojson,
            views_cobertura.portal_cobertura_geojson,
        )
        self.assertIs(
            views.portal_cobertura_municipios_geojson,
            views_cobertura.portal_cobertura_municipios_geojson,
        )

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_cobertura'), '/portal/cobertura/')
        self.assertEqual(reverse('portal_cobertura_api'), '/portal/cobertura/datos.json')
        self.assertEqual(
            reverse('portal_cobertura_geojson'),
            '/portal/cobertura/departamentos.geojson',
        )
        self.assertEqual(
            reverse('portal_cobertura_municipios_geojson'),
            '/portal/cobertura/municipios.geojson',
        )
