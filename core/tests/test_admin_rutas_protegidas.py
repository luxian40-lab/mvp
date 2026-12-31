"""Ninguna ruta propia de /admin/ responde sin sesión de administrador."""
import re

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.urls.admin_urls import urlpatterns

_RECUPERADAS = (
    'descargar_reportes', 'importar_estudiantes', 'importar_prospectos', 'calendario_campanas',
    'instruccion_alias', 'instrucciones', 'bot_comercial_admin_view', 'test_email_gmail',
    'subir_documento_curso', 'generando_curso_ia', 'api_estado_curso_ia', 'vista_previa_curso_ia',
)


def _rutas():
    for patron in urlpatterns:
        ruta = re.sub(r'<int:[^>]+>', '1', str(patron.pattern))
        ruta = re.sub(r'<uuid:[^>]+>', '00000000-0000-0000-0000-000000000000', ruta)
        yield '/' + ruta


@override_settings(SECURE_SSL_REDIRECT=False)
class RutasAdminProtegidasTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(raise_request_exception=False)

    def test_vistas_del_panel_piden_sesion(self):
        normal = User.objects.create_user('sin_staff', 'n@x.co', 'pass12345')
        for usuario in (None, normal):
            if usuario:
                self.client.force_login(usuario)
            for nombre in _RECUPERADAS:
                with self.subTest(nombre=nombre, usuario=bool(usuario)):
                    resp = self.client.post(reverse(nombre), {'fecha_inicio': '2026-01-01', 'fecha_fin': '2026-01-02'})
                    self.assertEqual(resp.status_code, 302)
                    self.assertIn('/admin/login/', resp['Location'])

    def test_ninguna_ruta_admin_abre_sin_sesion(self):
        abiertas = []
        for ruta in _rutas():
            for metodo in (self.client.get, self.client.post):
                cache.clear()
                resp = metodo(ruta)
                if resp.status_code not in (301, 302, 401, 403, 404, 405):
                    abiertas.append(f'{metodo.__name__} {ruta} -> {resp.status_code}')
        self.assertEqual(abiertas, [])
