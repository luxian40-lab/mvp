"""Los tres campos de solo lectura de la ficha viven en un mixin."""
from types import SimpleNamespace

from django.contrib.admin.sites import AdminSite
from django.test import SimpleTestCase

from core.admin.curso_ficha_resumen import CursoFichaResumenMixin
from core.admin.cursos import CursoAdmin
from core.models import Curso


class CursoFichaResumenMismoObjetoTests(SimpleTestCase):
    def test_los_campos_son_el_mixin(self):
        for nombre in (
            'tope_whatsapp_resumen',
            'constructor_oficial_enlace',
            'version_en_curso_resumen',
        ):
            self.assertIs(
                getattr(CursoAdmin, nombre),
                getattr(CursoFichaResumenMixin, nombre),
                nombre,
            )

    def test_la_ficha_sigue_con_los_mismos_campos(self):
        adm = CursoAdmin(Curso, AdminSite())
        self.assertEqual(
            adm.readonly_fields,
            (
                'course_engine_voz_preview',
                'tope_whatsapp_resumen',
                'version_en_curso_resumen',
                'constructor_oficial_enlace',
            ),
        )

    def test_sin_guardar_siguen_los_mismos_avisos(self):
        vacio = SimpleNamespace(pk=None)
        self.assertEqual(
            CursoFichaResumenMixin.tope_whatsapp_resumen(None, vacio),
            'Guarde el curso y cree módulos para ver el tope WA.',
        )
        self.assertEqual(
            CursoFichaResumenMixin.constructor_oficial_enlace(None, vacio),
            'Guarde el curso para abrir el constructor.',
        )
        self.assertEqual(
            CursoFichaResumenMixin.version_en_curso_resumen(None, vacio),
            '—',
        )
