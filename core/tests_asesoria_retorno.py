"""Corte T4: Continuemos/continuar sale de asesoría al curso, sin bucle de lista."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings

from core.models import SandboxCanalSesion
from core.sandbox_menu import MODO_ASESORIA, MODO_CURSOS, resolver_ruta_sandbox


@override_settings(SANDBOX_MENU_ENABLED=True)
class AsesoriaRetornoTests(TestCase):
    def setUp(self):
        self.tel = '573001234700'
        self.base = {
            'From': f'whatsapp:+{self.tel}',
            'To': 'whatsapp:+14155238886',
        }

    def _entrar_asesoria(self):
        d = resolver_ruta_sandbox({**self.base, 'Body': 'asesoria'})
        self.assertEqual(d.action, 'show_asesoria')
        self.assertEqual(
            SandboxCanalSesion.objects.get(telefono=self.tel).modo,
            MODO_ASESORIA,
        )

    def test_continuemos_con_curso_abierto_vuelve_a_cursos(self):
        self._entrar_asesoria()
        with patch(
            'core.lineas.principal.cursos._abiertos_del_mes',
            return_value=[SimpleNamespace(curso_id=53)],
        ):
            d = resolver_ruta_sandbox({**self.base, 'Body': 'continuemos'})

        self.assertEqual(d.action, 'cursos')
        self.assertEqual(
            SandboxCanalSesion.objects.get(telefono=self.tel).modo,
            MODO_CURSOS,
        )

    def test_continuar_con_curso_abierto_vuelve_a_cursos(self):
        self._entrar_asesoria()
        with patch(
            'core.lineas.principal.cursos._abiertos_del_mes',
            return_value=[SimpleNamespace(curso_id=7)],
        ):
            d = resolver_ruta_sandbox({**self.base, 'Body': 'continuar'})

        self.assertEqual(d.action, 'cursos')
        self.assertEqual(
            SandboxCanalSesion.objects.get(telefono=self.tel).modo,
            MODO_CURSOS,
        )

    def test_continuemos_sin_curso_no_abre_cursos(self):
        """Sin curso abierto, Continuemos no inventa 'cursos' (sigue el flujo previo de asesoría)."""
        self._entrar_asesoria()
        with patch(
            'core.lineas.principal.cursos._abiertos_del_mes',
            return_value=[],
        ):
            d = resolver_ruta_sandbox({**self.base, 'Body': 'continuemos'})

        self.assertNotEqual(d.action, 'cursos')
