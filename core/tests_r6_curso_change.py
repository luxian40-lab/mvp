"""change_view de la ficha del curso vive en un mixin."""
from django.test import SimpleTestCase

from core.admin.curso_change import CursoChangeMixin
from core.admin.cursos import CursoAdmin


class CursoChangeMismoObjetoTests(SimpleTestCase):
    def test_change_view_es_el_mixin(self):
        self.assertIs(CursoAdmin.change_view, CursoChangeMixin.change_view)