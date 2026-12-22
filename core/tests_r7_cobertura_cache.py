"""Si el caché de cobertura no lee, el mapa sigue y el error queda en el log."""
from unittest.mock import patch

from django.test import SimpleTestCase

from core.admin_vistas.views_cobertura_admin import get_cobertura_global


class CoberturaCacheLecturaNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_no_lee_recalcula_el_mapa(self):
        vivo = {'municipios': 1}
        with patch(
            'django.core.cache.cache.get',
            side_effect=RuntimeError('cache'),
        ):
            with patch('django.core.cache.cache.set'):
                with patch(
                    'core.admin_vistas.views_cobertura_admin.resumen_cobertura_geografica',
                    return_value=vivo,
                ):
                    with self.assertLogs(
                        'core.admin_vistas.views_cobertura_admin',
                        level='ERROR',
                    ) as logs:
                        data = get_cobertura_global()
        self.assertEqual(data['municipios'], 1)
        self.assertTrue(
            any('cobertura_cache_lectura' in linea for linea in logs.output)
        )

    def test_si_el_cache_no_guarda_devuelve_el_mapa(self):
        vivo = {'municipios': 2}
        with patch('django.core.cache.cache.get', return_value=None):
            with patch(
                'django.core.cache.cache.set',
                side_effect=RuntimeError('cache'),
            ):
                with patch(
                    'core.admin_vistas.views_cobertura_admin.resumen_cobertura_geografica',
                    return_value=vivo,
                ):
                    with self.assertLogs(
                        'core.admin_vistas.views_cobertura_admin',
                        level='ERROR',
                    ) as logs:
                        data = get_cobertura_global()
        self.assertEqual(data['municipios'], 2)
        self.assertTrue(
            any('cobertura_cache_guardar' in linea for linea in logs.output)
        )
