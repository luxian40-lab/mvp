"""Exportaciones Excel/CSV viven en un mixin; EstudianteAdmin debe compartir los mismos métodos."""
from django.test import SimpleTestCase

from core.admin.estudiante_exportar import EstudianteExportarMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteExportarMismoObjetoTests(SimpleTestCase):
    def test_las_exportaciones_son_el_mixin(self):
        for nombre in (
            'exportar_estudiantes_por_curso',
            'exportar_plantilla_importacion',
            'exportar_seleccion_ligera',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteExportarMixin, nombre),
                nombre,
            )