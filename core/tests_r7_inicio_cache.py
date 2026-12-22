"""Si el caché de fallo de la línea del inicio no guarda, el inicio sigue."""
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from core.admin.home_data import estado_una_linea, home_para


class InicioLineaCacheFalloNoSeCaeTests(SimpleTestCase):
    def test_si_no_guarda_el_fallo_el_inicio_sigue(self):
        with patch('core.admin.home_data.cache.get', return_value=None):
            with patch(
                'core.admin.home_data.cache.set',
                side_effect=RuntimeError('cache'),
            ):
                with patch(
                    'core.admin.home_data._graph_linea',
                    side_effect=RuntimeError('graph'),
                ):
                    with self.assertLogs(
                        'core.admin.home_data',
                        level='ERROR',
                    ) as logs:
                        dato = estado_una_linea('123', 'L1')
        self.assertEqual(dato['estado'], 'Sin dato')
        self.assertEqual(dato['id'], '123')
        self.assertTrue(
            any('inicio_linea_cache_fallo' in linea for linea in logs.output)
        )

    def test_si_no_guarda_el_dato_el_inicio_sigue(self):
        dato = {'estado': 'Conectada', 'numero': '***', 'calidad': 'Alta'}
        with patch('core.admin.home_data.cache.get', return_value=None):
            with patch(
                'core.admin.home_data.cache.set',
                side_effect=RuntimeError('cache'),
            ):
                with patch(
                    'core.admin.home_data._graph_linea',
                    return_value=dict(dato),
                ):
                    with self.assertLogs(
                        'core.admin.home_data',
                        level='ERROR',
                    ) as logs:
                        salida = estado_una_linea('123', 'L1')
        self.assertEqual(salida['estado'], 'Conectada')
        self.assertEqual(salida['id'], '123')
        self.assertTrue(
            any('inicio_linea_cache_guardar' in linea for linea in logs.output)
        )


class InicioCacheLecturaNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_no_lee_recalcula_el_inicio(self):
        user = Mock()
        user.pk = 9
        with patch(
            'core.admin.home_data.cache.get',
            side_effect=RuntimeError('cache'),
        ):
            with patch('core.admin.home_data.cache.set'):
                with patch(
                    'core.admin.home_data.construir_inicio',
                    return_value={'ok': True},
                ):
                    with self.assertLogs(
                        'core.admin.home_data',
                        level='ERROR',
                    ) as logs:
                        data = home_para(user)
        self.assertEqual(data, {'ok': True})
        self.assertTrue(
            any('inicio_cache_lectura' in linea for linea in logs.output)
        )


class InicioLineaCacheLecturaNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_de_linea_no_lee_pide_el_dato(self):
        dato = {'estado': 'Conectada', 'numero': '***', 'calidad': 'Alta'}
        with patch(
            'core.admin.home_data.cache.get',
            side_effect=RuntimeError('cache'),
        ):
            with patch('core.admin.home_data.cache.set'):
                with patch(
                    'core.admin.home_data._graph_linea',
                    return_value=dict(dato),
                ):
                    with self.assertLogs(
                        'core.admin.home_data',
                        level='ERROR',
                    ) as logs:
                        salida = estado_una_linea('123', 'L1')
        self.assertEqual(salida['estado'], 'Conectada')
        self.assertEqual(salida['id'], '123')
        self.assertTrue(
            any('inicio_linea_cache_lectura' in linea for linea in logs.output)
        )

