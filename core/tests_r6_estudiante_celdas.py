"""Las celdas de la ficha del estudiante viven en un mixin; la ficha sigue siendo la misma."""
from django.test import SimpleTestCase

from core.admin.estudiante_celdas import EstudianteCeldasMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteCeldasMismoObjetoTests(SimpleTestCase):
    def test_las_celdas_son_el_mixin(self):
        for nombre in (
            'mostrar_cursos_inscritos',
            'cursos_inscritos',
            'cliente_nombre',
            'estudiante_celda',
            'estado_chat_celda',
            '_enlace_diploma',
            'curso_celda',
            'grupos_display',
            'total_mensajes',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteCeldasMixin, nombre),
                nombre,
            )
