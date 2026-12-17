"""Abrir chat, diagnosticar y la nota viven en un mixin; la ficha sigue siendo la misma."""
from django.test import SimpleTestCase

from core.admin.estudiante_acciones_crm import EstudianteAccionesCrmMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteAccionesCrmMismoObjetoTests(SimpleTestCase):
    def test_las_acciones_son_el_mixin(self):
        for nombre in ('crm_abrir_chat', 'crm_diagnosticar', 'crm_anadir_nota'):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteAccionesCrmMixin, nombre),
                nombre,
            )

    def test_siguen_en_la_fila(self):
        self.assertEqual(
            EstudianteAdmin.actions_row,
            ('crm_abrir_chat', 'crm_diagnosticar', 'crm_anadir_nota'),
        )
