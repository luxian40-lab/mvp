"""Línea de tiempo, métricas y geo anotan el error y siguen con el resultado de siempre."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from core.models import Cliente
from portal.geo_catalogo import aplicar_ubicacion_dane
from portal.metricas_ejecutivas import resumen_ejecutivo_portal
from portal.timeline_service import timeline_organizacion


class TimelineNoSeCaeTests(TestCase):
    def test_si_la_campana_falla_la_linea_sigue(self):
        org = Cliente.objects.create(
            nombre='Org Tiempo',
            contacto_principal='Ana',
            email='tiempo@test.com',
            telefono='573009990041',
            activo=True,
        )
        with patch(
            'core.models.RespuestaCampanaUnica.objects.filter',
            side_effect=RuntimeError('campana'),
        ):
            with self.assertLogs('portal.timeline_service', level='ERROR') as logs:
                self.assertEqual(timeline_organizacion(org), [])
        self.assertTrue(any('portal_timeline_campanas' in linea for linea in logs.output))


class MetricasNoSeCaenTests(TestCase):
    def test_si_certificados_y_puntos_fallan_siguen_en_cero(self):
        org = Cliente.objects.create(
            nombre='Org Metricas',
            contacto_principal='Ana',
            email='metricas@test.com',
            telefono='573009990042',
            activo=True,
        )
        with patch(
            'core.certificados.models_certificados.Certificado.objects.filter',
            side_effect=RuntimeError('cert'),
        ), patch(
            'core.gamificacion.PerfilGamificacion.objects.filter',
            side_effect=RuntimeError('puntos'),
        ):
            with self.assertLogs('portal.metricas_ejecutivas', level='ERROR') as logs:
                data = resumen_ejecutivo_portal(org)
        self.assertEqual(data['total_certificados'], 0)
        self.assertEqual(data['puntos_promedio'], 0)
        self.assertTrue(any('portal_metricas_certificados' in linea for linea in logs.output))
        self.assertTrue(any('portal_metricas_puntos' in linea for linea in logs.output))


class GeoNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_falla_la_ubicacion_queda_guardada(self):
        estudiante = SimpleNamespace(
            municipio='',
            departamento='',
            territory_id='',
            save=lambda **kwargs: None,
        )
        ubic = SimpleNamespace(
            municipio='Abejorral',
            departamento='Antioquia',
            territory_id='05002',
        )
        with patch('portal.geo_catalogo.resolver_ubicacion', return_value=ubic), patch(
            'django.core.cache.cache.delete',
            side_effect=RuntimeError('cache'),
        ):
            with self.assertLogs('portal.geo_catalogo', level='ERROR') as logs:
                self.assertTrue(
                    aplicar_ubicacion_dane(estudiante, 'Abejorral', 'Antioquia', save=True)
                )
        self.assertEqual(estudiante.municipio, 'Abejorral')
        self.assertTrue(any('portal_geo_cache' in linea for linea in logs.output))
