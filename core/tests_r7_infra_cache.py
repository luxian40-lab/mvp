"""Si el caché del monitor no guarda, la copia local sigue y el error queda en el log."""
from unittest.mock import patch

from django.test import SimpleTestCase

from core.analitica import infra_monitor


class InfraCacheNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_no_guarda_queda_en_el_log(self):
        previo = dict(infra_monitor._LOCAL)
        try:
            with patch.object(
                infra_monitor.cache, 'set', side_effect=RuntimeError('cache'),
            ):
                with self.assertLogs(infra_monitor.__name__, level='ERROR') as logs:
                    infra_monitor._cache_set({'marca': 'prueba'})
            self.assertEqual(infra_monitor._LOCAL['payload'], {'marca': 'prueba'})
            self.assertTrue(
                any('infra_monitor_cache' in linea for linea in logs.output)
            )
        finally:
            infra_monitor._LOCAL.clear()
            infra_monitor._LOCAL.update(previo)
