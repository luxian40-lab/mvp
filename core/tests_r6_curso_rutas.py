"""Rutas de voz y constructor del curso viven en un mixin (R6)."""
from django.test import SimpleTestCase

from core.admin.curso_rutas import CursoRutasMixin
from core.admin.cursos import CursoAdmin


class CursoRutasMismoObjetoTests(SimpleTestCase):
    def test_los_metodos_son_el_mixin(self):
        for nombre in (
            'get_urls',
            'preview_voz_curso_view',
            'course_engine_voz_preview',
            'constructor_curso_view',
        ):
            self.assertIs(
                getattr(CursoAdmin, nombre),
                getattr(CursoRutasMixin, nombre),
                nombre,
            )