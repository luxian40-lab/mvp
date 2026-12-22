"""Si el caché de conocimiento no lee, el prompt se arma y el error queda en el log."""
from unittest.mock import patch

from django.test import SimpleTestCase

from core.agentes.conocimiento_agentes import bloque_conocimiento


class ConocimientoCacheLecturaNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_no_lee_arma_el_bloque(self):
        with patch(
            'core.agentes.conocimiento_agentes.cache.get',
            side_effect=RuntimeError('cache'),
        ):
            with patch('core.agentes.conocimiento_agentes.cache.set'):
                with patch(
                    'core.agentes.models_agentes.ConocimientoAgente.objects.filter',
                ) as filtro:
                    filtro.return_value.filter.return_value = filtro.return_value
                    filtro.return_value.exclude.return_value = filtro.return_value
                    filtro.return_value.order_by.return_value.values_list.return_value = []
                    with self.assertLogs(
                        'core.agentes.conocimiento_agentes',
                        level='ERROR',
                    ) as logs:
                        texto = bloque_conocimiento('ventas')
        self.assertEqual(texto, '')
        self.assertTrue(
            any('conocimiento_cache_lectura' in linea for linea in logs.output)
        )
