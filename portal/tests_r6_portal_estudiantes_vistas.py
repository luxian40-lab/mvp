"""Estudiantes vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_estudiantes


class EstudiantesMismoObjetoTests(SimpleTestCase):
    def test_vistas_estudiantes_son_el_mismo_objeto(self):
        for nombre in (
            'estudiantes',
            'estudiante_detalle',
            'exportar_estudiantes_excel',
            'exportar_avance_excel',
        ):
            self.assertIs(
                getattr(views, nombre),
                getattr(views_estudiantes, nombre),
                nombre,
            )

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_estudiantes'), '/portal/estudiantes/')
        self.assertEqual(
            reverse('portal_estudiante_detalle', args=[7]),
            '/portal/estudiantes/7/',
        )
        self.assertEqual(
            reverse('portal_exportar_estudiantes'),
            '/portal/estudiantes/exportar/',
        )
        self.assertEqual(
            reverse('portal_exportar_avance'),
            '/portal/estudiantes/exportar/avance/',
        )
