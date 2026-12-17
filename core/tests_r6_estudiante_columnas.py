"""Las columnas CRM del estudiante viven en un mixin; la ficha sigue siendo la misma."""
from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from core.admin.estudiante_columnas_crm import EstudianteColumnasCrmMixin
from core.admin.estudiantes import EstudianteAdmin
from core.models import Estudiante


class EstudianteColumnasMismoObjetoTests(SimpleTestCase):
    def test_las_columnas_son_el_mixin(self):
        for nombre in (
            '_estado_crm',
            'crm_estudiante',
            'crm_organizacion',
            'crm_plan',
            'crm_curso',
            'crm_estado_chat_espejo',
            'crm_estados_linea',
            'crm_estado',
            'crm_actividad',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteColumnasCrmMixin, nombre),
                nombre,
            )

    def test_el_listado_sigue_con_las_mismas_columnas(self):
        adm = EstudianteAdmin(Estudiante, AdminSite())
        self.assertEqual(
            adm.list_display,
            (
                'crm_estudiante',
                'crm_organizacion',
                'crm_plan',
                'crm_curso',
                'crm_estado_chat_espejo',
                'crm_estados_linea',
                'crm_estado',
                'crm_actividad',
            ),
        )
