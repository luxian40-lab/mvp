"""Autoría portal: flag, tenancy y publicación solo eki_ops."""

import json

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from core.cursos.constructor.servicio import crear_modulo
from core.models import Cliente, Curso, PasoModulo
from portal.models import PortalUsuario


@override_settings(SECURE_SSL_REDIRECT=False)
class PortalAutoriaFlagTests(TestCase):
    def setUp(self):
        self.http = Client()
        self.org = Cliente.objects.create(
            nombre='Org Aut',
            contacto_principal='A',
            email='aut@test.com',
            telefono='573001111501',
            activo=True,
            portal_productos='cursos',
        )
        self.curso = Curso.objects.create(nombre='Curso Aut', cliente=self.org, activo=True)
        self.admin = User.objects.create_user('aut_admin', 'a@aut.com', 'pass')
        PortalUsuario.objects.create(user=self.admin, organizacion=self.org, rol='admin')
        self.http.post('/portal/login/', {'username': 'aut_admin', 'password': 'pass'})

    @override_settings(EKI_PORTAL_AUTORIA=False)
    def test_flag_off_api_estructura_404(self):
        r = self.http.get(f'/portal/api/autoria/cursos/{self.curso.pk}/estructura/')
        self.assertEqual(r.status_code, 404)

    @override_settings(EKI_PORTAL_AUTORIA=False)
    def test_flag_off_pagina_404(self):
        r = self.http.get(f'/portal/cursos/{self.curso.pk}/autoria/')
        self.assertEqual(r.status_code, 404)


@override_settings(SECURE_SSL_REDIRECT=False, EKI_PORTAL_AUTORIA=True, EKI_CONSTRUCTOR_CURSOS=True)
class PortalAutoriaTenancyTests(TestCase):
    def setUp(self):
        self.http = Client()
        self.org_a = Cliente.objects.create(
            nombre='Org A Aut',
            contacto_principal='A',
            email='aut-a@test.com',
            telefono='573001111511',
            activo=True,
            portal_productos='cursos',
        )
        self.org_b = Cliente.objects.create(
            nombre='Org B Aut',
            contacto_principal='B',
            email='aut-b@test.com',
            telefono='573001111512',
            activo=True,
            portal_productos='cursos',
        )
        self.curso_a = Curso.objects.create(nombre='Curso A', cliente=self.org_a, activo=True)
        self.curso_b = Curso.objects.create(nombre='Curso B', cliente=self.org_b, activo=True)
        self.admin_a = User.objects.create_user('aut_a', 'a@t.com', 'pass')
        PortalUsuario.objects.create(user=self.admin_a, organizacion=self.org_a, rol='admin')
        self.ops = User.objects.create_user('aut_ops', 'ops@t.com', 'pass')
        PortalUsuario.objects.create(user=self.ops, organizacion=self.org_a, rol='eki_ops')

    def _login(self, username):
        self.http.post('/portal/login/', {'username': username, 'password': 'pass'})

    def test_admin_crea_modulo_propio(self):
        self._login('aut_a')
        r = self.http.post(
            f'/portal/api/autoria/cursos/{self.curso_a.pk}/modulos/',
            data=json.dumps({'titulo': 'Módulo portal'}),
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertTrue(data['ok'])
        self.assertEqual(self.curso_a.modulos.count(), 1)

    def test_admin_no_escribe_curso_ajeno(self):
        self._login('aut_a')
        r = self.http.post(
            f'/portal/api/autoria/cursos/{self.curso_b.pk}/modulos/',
            data=json.dumps({'titulo': 'Intruso'}),
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 403)

    def test_admin_no_publica(self):
        self._login('aut_a')
        crear_modulo(self.curso_a, titulo='M1')
        r = self.http.post(f'/portal/api/autoria/cursos/{self.curso_a.pk}/publicar/')
        self.assertEqual(r.status_code, 403)

    def test_eki_ops_publica_con_versiones(self):
        self._login('aut_ops')
        crear_modulo(self.curso_b, titulo='M ops')
        bloque = self.curso_b.modulos.first().secciones.first()
        from core.cursos.constructor.servicio import crear_mensaje_texto

        crear_mensaje_texto(bloque, contenido='hola', activo=True)
        with override_settings(EKI_CURSO_VERSIONES=True):
            r = self.http.post(
                f'/portal/api/autoria/cursos/{self.curso_b.pk}/publicar/',
                data=json.dumps({'nota': 'desde portal'}),
                content_type='application/json',
            )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['ok'])
        self.curso_b.refresh_from_db()
        self.assertIsNotNone(self.curso_b.version_publicada_id)

    def test_pagina_lista_modulos_y_crea_mensaje(self):
        self._login('aut_a')
        mod = crear_modulo(self.curso_a, titulo='M página')
        bloque = mod.secciones.first()
        r = self.http.get(f'/portal/cursos/{self.curso_a.pk}/autoria/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'M página')
        r2 = self.http.post(
            f'/portal/cursos/{self.curso_a.pk}/autoria/',
            {
                'action': 'mensaje_texto',
                'bloque_id': str(bloque.pk),
                'contenido': 'Texto desde formulario',
            },
        )
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(PasoModulo.objects.filter(modulo=mod).count(), 1)