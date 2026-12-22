"""Si borrar el caché del CRM falla, el listado igual redirige y deja rastro."""
from unittest.mock import Mock, patch

from django.http import QueryDict
from django.test import SimpleTestCase

from core.admin.estudiante_listado_query import EstudianteListadoQueryMixin


class ListadoCacheBorrarNoSeCaeTests(SimpleTestCase):
    def test_si_no_borra_el_cache_el_listado_redirige(self):
        request = Mock()
        request.user.pk = 1
        request.GET = QueryDict('crm_refresh=1&curso=7')
        request.path = '/admin/core/estudiante/'
        mixin = EstudianteListadoQueryMixin()
        with patch(
            'django.core.cache.cache.delete',
            side_effect=RuntimeError('cache'),
        ):
            with patch(
                'core.admin.estudiante_listado_query.redirect',
                return_value='redir',
            ) as redir:
                with self.assertLogs(
                    'core.admin.estudiante_listado_query',
                    level='ERROR',
                ) as logs:
                    salida = mixin.changelist_view(request)
        self.assertEqual(salida, 'redir')
        redir.assert_called_once()
        destino = redir.call_args[0][0]
        self.assertIn('curso=7', destino)
        self.assertNotIn('crm_refresh', destino)
        self.assertTrue(
            any('crm_cache_borrar' in linea for linea in logs.output)
        )
