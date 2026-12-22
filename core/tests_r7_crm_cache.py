"""Si el caché del CRM no guarda, el listado sigue y el error queda en el log."""
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from core.admin.estudiantes_crm import datos_crm


class CrmCacheGuardarNoSeCaeTests(SimpleTestCase):
    def test_si_el_cache_no_guarda_devuelve_el_payload(self):
        request = Mock()
        request.user.pk = 1
        request.GET.lists.return_value = []
        with patch('django.core.cache.cache.get', return_value=None):
            with patch(
                'django.core.cache.cache.set',
                side_effect=RuntimeError('cache'),
            ):
                with patch(
                    'core.admin.estudiantes_crm.armar_crm',
                    return_value={'ok': True},
                ):
                    with self.assertLogs(
                        'core.admin.estudiantes_crm',
                        level='ERROR',
                    ) as logs:
                        payload = datos_crm(Mock(), request, Mock())
        self.assertEqual(payload, {'ok': True})
        self.assertTrue(
            any('crm_cache_guardar' in linea for linea in logs.output)
        )

    def test_si_el_cache_no_lee_arma_el_payload(self):
        request = Mock()
        request.user.pk = 1
        request.GET.lists.return_value = []
        with patch(
            'django.core.cache.cache.get',
            side_effect=RuntimeError('cache'),
        ):
            with patch('django.core.cache.cache.set'):
                with patch(
                    'core.admin.estudiantes_crm.armar_crm',
                    return_value={'ok': True},
                ):
                    with self.assertLogs(
                        'core.admin.estudiantes_crm',
                        level='ERROR',
                    ) as logs:
                        payload = datos_crm(Mock(), request, Mock())
        self.assertEqual(payload, {'ok': True})
        self.assertTrue(
            any('crm_cache_lectura' in linea for linea in logs.output)
        )
