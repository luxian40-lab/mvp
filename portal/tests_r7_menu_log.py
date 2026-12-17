"""Menú y conteo de PQRS anotan el error y siguen con el resultado de siempre."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from portal.capabilities import _empleabilidad_portal_pausada, org_tiene_gei_operativo
from portal.context_processors import pqrs_pendientes


class MenuNoSeCaeTests(SimpleTestCase):
    def test_pausa_falla_y_el_modulo_sigue_pausado(self):
        with patch(
            'core.analitica.empleabilidad_pausa.empleabilidad_en_pausa',
            side_effect=RuntimeError('pausa'),
        ):
            with self.assertLogs('portal.capabilities', level='ERROR') as logs:
                self.assertTrue(_empleabilidad_portal_pausada())
        self.assertTrue(any('portal_empleabilidad_pausa' in linea for linea in logs.output))

    def test_gei_sigue_con_la_consulta_siguiente(self):
        org = SimpleNamespace(pk=7)
        with patch('core.models.Curso.objects.filter', side_effect=RuntimeError('cursos')):
            with patch('formulario.models.TipoFormulario.objects.filter') as tipos:
                tipos.return_value.exists.return_value = True
                with self.assertLogs('portal.capabilities', level='ERROR') as logs:
                    self.assertTrue(org_tiene_gei_operativo(org))
        self.assertTrue(any('portal_gei_cursos' in linea for linea in logs.output))

    def test_gei_en_falso_si_las_tres_fallan(self):
        org = SimpleNamespace(pk=7)
        with patch('core.models.Curso.objects.filter', side_effect=RuntimeError('cursos')):
            with patch(
                'formulario.models.TipoFormulario.objects.filter',
                side_effect=RuntimeError('tipos'),
            ):
                with patch(
                    'formulario.models.FichaGEI.objects.filter',
                    side_effect=RuntimeError('fichas'),
                ):
                    with self.assertLogs('portal.capabilities', level='ERROR') as logs:
                        self.assertFalse(org_tiene_gei_operativo(org))
        for nombre in ('portal_gei_cursos', 'portal_gei_tipos', 'portal_gei_fichas'):
            self.assertTrue(any(nombre in linea for linea in logs.output), nombre)

    def test_pqrs_en_cero_si_el_conteo_falla(self):
        request = SimpleNamespace(
            portal_usuario=SimpleNamespace(organizacion=SimpleNamespace(pk=1)),
        )
        with patch(
            'portal.context_processors.SolicitudSoporte.objects.filter',
            side_effect=RuntimeError('pqrs'),
        ):
            with self.assertLogs('portal.context_processors', level='ERROR') as logs:
                self.assertEqual(pqrs_pendientes(request), {'pendientes_count': 0})
        self.assertTrue(any('portal_pqrs_pendientes' in linea for linea in logs.output))
