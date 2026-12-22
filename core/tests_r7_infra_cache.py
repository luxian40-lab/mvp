"""Si el caché del monitor no guarda, la copia local sigue y el error queda en el log."""
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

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


class InfraAvisoNoSeCaeTests(SimpleTestCase):
    def test_si_no_guarda_el_nivel_el_aviso_sigue(self):
        with patch.object(
            infra_monitor.cache, 'set', side_effect=RuntimeError('cache'),
        ):
            with self.assertLogs(infra_monitor.__name__, level='ERROR') as logs:
                result = infra_monitor.maybe_notify_infra_act({'overall': 'ok'})
        self.assertEqual(result, {'sent': False, 'skipped': True, 'reason': 'ok_or_watch'})
        self.assertTrue(
            any('infra_monitor_aviso_nivel' in linea for linea in logs.output)
        )

    def test_si_no_lee_el_nivel_el_aviso_sigue(self):
        with patch.object(
            infra_monitor.cache, 'get', side_effect=RuntimeError('cache'),
        ):
            with self.assertLogs(infra_monitor.__name__, level='ERROR') as logs:
                result = infra_monitor.maybe_notify_infra_act({'overall': 'ok'})
        self.assertEqual(result, {'sent': False, 'skipped': True, 'reason': 'ok_or_watch'})
        self.assertTrue(
            any('infra_monitor_aviso_lectura' in linea for linea in logs.output)
        )

    def test_si_no_lee_el_plazo_el_aviso_sigue(self):
        def leer(key, default=None):
            if key == infra_monitor.NOTIFY_COOLDOWN_KEY:
                raise RuntimeError('cache')
            return None

        with patch.object(infra_monitor.cache, 'get', side_effect=leer):
            with self.assertLogs(infra_monitor.__name__, level='ERROR') as logs:
                result = infra_monitor.maybe_notify_infra_act({'overall': 'act'})
        self.assertEqual(result, {'sent': False, 'skipped': True, 'reason': 'no_recipients'})
        self.assertTrue(
            any('infra_monitor_aviso_plazo' in linea for linea in logs.output)
        )

    def test_si_no_guarda_el_plazo_el_aviso_igual_queda_enviado(self):
        with patch.object(infra_monitor.cache, 'get', return_value=None):
            with patch.object(
                infra_monitor.cache, 'set', side_effect=RuntimeError('cache'),
            ):
                with patch('django.core.mail.mail_admins') as mail:
                    with override_settings(
                        ADMINS=[('ops', 'ops@example.com')],
                        INFRA_ALERT_EMAILS='',
                    ):
                        with self.assertLogs(
                            infra_monitor.__name__, level='ERROR',
                        ) as logs:
                            result = infra_monitor.maybe_notify_infra_act(
                                {'overall': 'act', 'advisor': {}},
                            )
        self.assertEqual(
            result,
            {'sent': True, 'skipped': False, 'reason': 'transition_to_act'},
        )
        mail.assert_called_once()
        self.assertTrue(
            any('infra_monitor_aviso_cooldown' in linea for linea in logs.output)
        )


class InfraHeaderCacheNoSeCaeTests(SimpleTestCase):
    def test_si_no_lee_el_strip_el_header_sigue(self):
        probes = {
            '_redis_status': {'ok': True},
            '_db_status': {'ok': True},
            '_s3_status': {'ok': True},
            '_celery_workers_ok': {'ok': True, 'mode': 'ok'},
            '_whatsapp_configured': {'ok': True, 'hint': 'ok'},
        }
        with patch.object(
            infra_monitor.cache, 'get', side_effect=RuntimeError('cache'),
        ):
            with patch.object(infra_monitor.cache, 'set'):
                with patch.object(
                    infra_monitor, '_redis_status', return_value=probes['_redis_status'],
                ):
                    with patch.object(
                        infra_monitor, '_db_status', return_value=probes['_db_status'],
                    ):
                        with patch.object(
                            infra_monitor, '_s3_status', return_value=probes['_s3_status'],
                        ):
                            with patch.object(
                                infra_monitor,
                                '_celery_workers_ok',
                                return_value=probes['_celery_workers_ok'],
                            ):
                                with patch.object(
                                    infra_monitor,
                                    '_whatsapp_configured',
                                    return_value=probes['_whatsapp_configured'],
                                ):
                                    with self.assertLogs(
                                        infra_monitor.__name__, level='ERROR',
                                    ) as logs:
                                        chips = infra_monitor.header_health_strip()
        self.assertEqual(len(chips), 5)
        self.assertTrue(
            any('infra_monitor_header_lectura' in linea for linea in logs.output)
        )

    def test_si_no_guarda_el_strip_el_header_sigue(self):
        probes = {
            '_redis_status': {'ok': True},
            '_db_status': {'ok': True},
            '_s3_status': {'ok': True},
            '_celery_workers_ok': {'ok': True, 'mode': 'ok'},
            '_whatsapp_configured': {'ok': True, 'hint': 'ok'},
        }
        with patch.object(infra_monitor.cache, 'get', return_value=None):
            with patch.object(
                infra_monitor.cache, 'set', side_effect=RuntimeError('cache'),
            ):
                with patch.object(
                    infra_monitor, '_redis_status', return_value=probes['_redis_status'],
                ):
                    with patch.object(
                        infra_monitor, '_db_status', return_value=probes['_db_status'],
                    ):
                        with patch.object(
                            infra_monitor, '_s3_status', return_value=probes['_s3_status'],
                        ):
                            with patch.object(
                                infra_monitor,
                                '_celery_workers_ok',
                                return_value=probes['_celery_workers_ok'],
                            ):
                                with patch.object(
                                    infra_monitor,
                                    '_whatsapp_configured',
                                    return_value=probes['_whatsapp_configured'],
                                ):
                                    with self.assertLogs(
                                        infra_monitor.__name__, level='ERROR',
                                    ) as logs:
                                        chips = infra_monitor.header_health_strip()
        self.assertEqual(len(chips), 5)
        self.assertTrue(
            any('infra_monitor_header_cache' in linea for linea in logs.output)
        )
