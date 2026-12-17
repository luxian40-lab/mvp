"""Cursos del portal viven en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_cursos


class CursosMismoObjetoTests(SimpleTestCase):
    def test_vistas_cursos_son_el_mismo_objeto(self):
        for nombre in (
            'cursos_lista',
            'portal_curso_crear_stub',
            'portal_curso_flujo',
            'portal_curso_agregar_modulo',
            'PROGRAMAS_FABRICA',
        ):
            self.assertIs(getattr(views, nombre), getattr(views_cursos, nombre), nombre)

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_cursos'), '/portal/cursos/')
        self.assertEqual(reverse('portal_curso_crear_stub'), '/portal/cursos/nuevo/')
        self.assertEqual(reverse('portal_curso_flujo', args=[4]), '/portal/cursos/4/flujo/')
        self.assertEqual(
            reverse('portal_curso_agregar_modulo', args=[4]),
            '/portal/cursos/4/modulos/agregar/',
        )
