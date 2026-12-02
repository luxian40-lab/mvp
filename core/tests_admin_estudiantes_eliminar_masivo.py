"""Admin estudiantes — confirmación borrado masivo (A2 P0-1)."""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from core.models import Estudiante


class EliminarEstudiantesMasivoAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser('admin_a2_del', 'del@x.co', 'pass12345')
        self.http = Client()
        self.http.force_login(self.user)
        self.est = Estudiante.objects.create(
            cedula='A2DEL01',
            nombre='Borrable',
            telefono='573001119901',
            activo=True,
        )

    def test_accion_sin_confirmacion_no_borra(self):
        r = self.http.post(
            reverse('admin:core_estudiante_changelist'),
            {
                'action': 'eliminar_estudiantes_seguro',
                'post': 'yes',
                '_selected_action': [str(self.est.pk)],
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'ELIMINAR')
        self.assertTrue(Estudiante.objects.filter(pk=self.est.pk).exists())

    def test_accion_con_confirm_eliminar_borra(self):
        self.http.post(
            reverse('admin:core_estudiante_changelist'),
            {
                'action': 'eliminar_estudiantes_seguro',
                'post': 'yes',
                '_selected_action': [str(self.est.pk)],
            },
        )
        r = self.http.post(
            reverse('admin:core_estudiante_changelist'),
            {
                'action': 'eliminar_estudiantes_seguro',
                'post': 'yes',
                'aplicar': '1',
                'confirmacion': 'ELIMINAR',
                '_selected_action': [str(self.est.pk)],
            },
        )
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Estudiante.objects.filter(pk=self.est.pk).exists())