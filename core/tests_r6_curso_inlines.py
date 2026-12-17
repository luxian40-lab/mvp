"""Inlines del curso viven en otro módulo; cursos.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from core.admin import cursos
from core.admin import curso_inlines


class CursoInlinesMismoObjetoTests(SimpleTestCase):
    def test_inlines_son_el_mismo_objeto(self):
        for nombre in (
            'ModuloInline',
            'DocumentoRAGInline',
            'PreguntaAbiertaFinalInline',
            'TipoOrganizacionCursoFilter',
        ):
            self.assertIs(getattr(cursos, nombre), getattr(curso_inlines, nombre), nombre)

    def test_la_ficha_sigue_usando_esos_inlines(self):
        self.assertEqual(
            list(cursos.CursoAdmin.inlines),
            [
                curso_inlines.ModuloInline,
                curso_inlines.DocumentoRAGInline,
                curso_inlines.PreguntaAbiertaFinalInline,
            ],
        )
        self.assertIn(curso_inlines.TipoOrganizacionCursoFilter, cursos.CursoAdmin.list_filter)
