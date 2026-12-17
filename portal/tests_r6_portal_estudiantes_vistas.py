"""Estudiantes vive en otro módulo; views.py sigue exportando el mismo objeto."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, TestCase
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


class EstudianteDetalleNoSeCaeTests(TestCase):
    def test_la_ficha_sigue_si_la_gamificacion_falla(self):
        from core.models import Cliente, Estudiante
        from portal.views_estudiantes import estudiante_detalle

        org = Cliente.objects.create(
            nombre='Org Ficha',
            contacto_principal='A',
            email='ficha@test.com',
            telefono='573001110099',
            activo=True,
        )
        est = Estudiante.objects.create(
            cedula='ficha1',
            nombre='Ana Ficha',
            telefono='573001110098',
            cliente=org,
            activo=True,
            estado_chat='ACTIVO',
        )
        request = RequestFactory().get(f'/portal/estudiantes/{est.pk}/')
        request.portal_usuario = SimpleNamespace(organizacion=org, rol='admin')
        with patch(
            'core.gamificacion.modo.gamificacion_activa',
            side_effect=RuntimeError('gamificacion'),
        ):
            resp = estudiante_detalle(request, est.pk)
        self.assertEqual(resp.status_code, 200)
