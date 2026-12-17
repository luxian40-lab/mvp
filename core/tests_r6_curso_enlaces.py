"""Enlaces/columnas sueltas de la ficha del curso viven en un mixin."""
from django.test import SimpleTestCase

from core.admin.curso_enlaces import CursoEnlacesMixin
from core.admin.cursos import CursoAdmin


class CursoEnlacesMismoObjetoTests(SimpleTestCase):
    def test_los_metodos_son_el_mixin(self):
        self.assertIs(CursoAdmin.ver_modulos_link, CursoEnlacesMixin.ver_modulos_link)
        self.assertIs(CursoAdmin.docs_rag_count, CursoEnlacesMixin.docs_rag_count)