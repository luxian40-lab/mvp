"""Alta, formulario y guardado de inlines del curso viven en un mixin."""
from django.test import SimpleTestCase

from core.admin.curso_formulario import CursoFormularioMixin
from core.admin.cursos import CursoAdmin


class CursoFormularioMismoObjetoTests(SimpleTestCase):
    def test_los_metodos_son_el_mixin(self):
        for nombre in (
            'add_view',
            'get_form',
            'save_formset',
        ):
            self.assertIs(
                getattr(CursoAdmin, nombre),
                getattr(CursoFormularioMixin, nombre),
                nombre,
            )