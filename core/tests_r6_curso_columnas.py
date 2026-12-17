"""Las columnas del listado de cursos viven en un mixin; el listado sigue igual."""
from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from core.admin.curso_columnas import CursoColumnasListadoMixin
from core.admin.cursos import CursoAdmin
from core.models import Curso


class CursoColumnasMismoObjetoTests(SimpleTestCase):
    def test_las_columnas_son_el_mixin(self):
        for nombre in (
            'cliente_nombre',
            'logo_org',
            'experiencia_display',
            'total_modulos_display',
        ):
            self.assertIs(
                getattr(CursoAdmin, nombre),
                getattr(CursoColumnasListadoMixin, nombre),
                nombre,
            )

    def test_el_listado_sigue_con_las_mismas_columnas(self):
        adm = CursoAdmin(Curso, AdminSite())
        self.assertEqual(
            adm.list_display,
            (
                'logo_org',
                'nombre',
                'cliente_nombre',
                'experiencia_display',
                'total_modulos_display',
                'activo',
            ),
        )
