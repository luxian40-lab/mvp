"""Tests core.curso.copiar_cursos — Alitic → Analytics (Pruebas)."""
from django.contrib.auth import get_user_model
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.curso.copiar_cursos import (
    ClienteOrigenNoEncontrado,
    copiar_cursos_a_pruebas,
    obtener_cliente_analytics_origen,
)
from core.models import Cliente, Curso, Estudiante, ProgresoEstudiante


class CopiarCursosCoreTest(TestCase):
    def test_copiar_cursos_desde_alitic(self):
        alitic = Cliente.objects.create(nombre='Alitic', nit='800100100-1', activo=True)
        Curso.objects.create(nombre='Crea y Vende', cliente=alitic, descripcion='D', activo=True)
        otro = Cliente.objects.create(nombre='Otro SA', nit='800100200-3', activo=True)
        c2 = Curso.objects.create(nombre='No copiar', cliente=otro, descripcion='X', activo=True)
        est = Estudiante.objects.create(
            nombre='Alumno', cedula='1', telefono='573001', cliente=alitic, activo=True,
        )
        ProgresoEstudiante.objects.create(
            estudiante=est, curso=Curso.objects.get(nombre='Crea y Vende'),
        )

        result = copiar_cursos_a_pruebas(reset=True)

        self.assertEqual(result.origen.pk, alitic.pk)
        self.assertEqual(result.destino.nombre, 'Analytics (Pruebas)')
        self.assertEqual(result.total_copiados, 1)
        self.assertTrue(
            Curso.objects.filter(cliente=result.destino, nombre__icontains='Crea y Vende').exists()
        )
        self.assertFalse(Estudiante.objects.filter(cliente=result.destino).exists())
        self.assertTrue(c2.pk)

    def test_origen_default_es_alitic_no_fallback(self):
        Cliente.objects.create(nombre='AGRONEXO', nit='900001-1', activo=True)
        with self.assertRaises(ClienteOrigenNoEncontrado):
            obtener_cliente_analytics_origen()


@override_settings(SECURE_SSL_REDIRECT=False)
class CopiarAnalyticsAdminConfirmTests(TestCase):
    """A3 P0-1: la acción legacy no copia sin pantalla intermedia."""

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser(
            username='qa_copiar_admin',
            email='qa_copiar_admin@example.com',
            password='test-pass-copiar',
        )
        self.client = Client()
        self.client.force_login(self.user)
        self.alitic = Cliente.objects.create(nombre='Alitic', nit='800100100-1', activo=True)
        self.curso = Curso.objects.create(
            nombre='Crea y Vende', cliente=self.alitic, descripcion='D', activo=True,
        )

    def _post(self, *, post_yes=False):
        data = {
            'action': 'copiar_a_analytics_pruebas',
            ACTION_CHECKBOX_NAME: str(self.curso.pk),
        }
        if post_yes:
            data['post'] = 'yes'
        return self.client.post(reverse('admin:core_curso_changelist'), data)

    def test_primera_pasada_muestra_confirmacion_sin_copiar(self):
        resp = self._post()
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Copiar a Analytics (Pruebas)')
        self.assertContains(resp, 'Sí, copiar a pruebas')
        self.assertFalse(
            Curso.objects.filter(cliente__nombre='Analytics (Pruebas)').exists()
        )

    def test_confirmacion_ejecuta_copia(self):
        resp = self._post(post_yes=True)
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            Curso.objects.filter(
                cliente__nombre='Analytics (Pruebas)',
                nombre__icontains='Crea y Vende',
            ).exists()
        )


@override_settings(SECURE_SSL_REDIRECT=False)
class ActivarDesactivarCursoConfirmTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser(
            username='qa_activo_curso',
            email='qa_activo_curso@example.com',
            password='test-pass-activo',
        )
        self.client = Client()
        self.client.force_login(self.user)
        org = Cliente.objects.create(nombre='OrgAct', nit='800100300-9', activo=True)
        self.curso = Curso.objects.create(
            nombre='Curso pausa', cliente=org, descripcion='D', activo=True,
        )

    def _post(self, action, *, post_yes=False):
        data = {
            'action': action,
            ACTION_CHECKBOX_NAME: str(self.curso.pk),
        }
        if post_yes:
            data['post'] = 'yes'
        return self.client.post(reverse('admin:core_curso_changelist'), data)

    def test_desactivar_pide_confirmacion(self):
        resp = self._post('desactivar_cursos')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Desactivar cursos')
        self.curso.refresh_from_db()
        self.assertTrue(self.curso.activo)

    def test_desactivar_confirmado(self):
        resp = self._post('desactivar_cursos', post_yes=True)
        self.assertEqual(resp.status_code, 302)
        self.curso.refresh_from_db()
        self.assertFalse(self.curso.activo)


@override_settings(SECURE_SSL_REDIRECT=False)
class ActivarDesactivarCursoConfirmTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser(
            username='qa_activo_curso',
            email='qa_activo_curso@example.com',
            password='test-pass-activo',
        )
        self.client = Client()
        self.client.force_login(self.user)
        org = Cliente.objects.create(nombre='OrgAct', nit='800100300-9', activo=True)
        self.curso = Curso.objects.create(
            nombre='Curso pausa', cliente=org, descripcion='D', activo=True,
        )

    def _post(self, action, *, post_yes=False):
        data = {
            'action': action,
            ACTION_CHECKBOX_NAME: str(self.curso.pk),
        }
        if post_yes:
            data['post'] = 'yes'
        return self.client.post(reverse('admin:core_curso_changelist'), data)

    def test_desactivar_pide_confirmacion(self):
        resp = self._post('desactivar_cursos')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Desactivar cursos')
        self.curso.refresh_from_db()
        self.assertTrue(self.curso.activo)

    def test_desactivar_confirmado(self):
        resp = self._post('desactivar_cursos', post_yes=True)
        self.assertEqual(resp.status_code, 302)
        self.curso.refresh_from_db()
        self.assertFalse(self.curso.activo)
