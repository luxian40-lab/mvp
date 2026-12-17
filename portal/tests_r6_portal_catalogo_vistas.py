"""Catálogo, precios y margen viven en otro módulo; views.py reexporta."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_catalogo


class CatalogoMismoObjetoTests(SimpleTestCase):
    def test_vistas_catalogo_son_el_mismo_objeto(self):
        for nombre in (
            'portal_catalogo',
            'portal_catalogo_crear',
            'portal_catalogo_editar',
            'portal_catalogo_plantilla',
            'portal_catalogo_importar',
            'portal_precios',
            'portal_precios_crear',
            'portal_precios_editar',
            'portal_margen',
        ):
            self.assertIs(getattr(views, nombre), getattr(views_catalogo, nombre), nombre)

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_catalogo'), '/portal/catalogo/')
        self.assertEqual(reverse('portal_precios'), '/portal/precios/')
        self.assertEqual(reverse('portal_margen'), '/portal/margen/')
        self.assertEqual(
            reverse('portal_catalogo_editar', args=[4]),
            '/portal/catalogo/4/editar/',
        )
