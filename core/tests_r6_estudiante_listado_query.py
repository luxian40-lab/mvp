"""Búsqueda y queryset del listado viven en un mixin; EstudianteAdmin debe compartir los mismos métodos."""
from django.test import SimpleTestCase

from core.admin.estudiante_listado_query import EstudianteListadoQueryMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteListadoQueryMismoObjetoTests(SimpleTestCase):
    def test_la_busqueda_y_el_queryset_son_el_mixin(self):
        for nombre in (
            'get_list_display',
            'get_search_results',
            'get_queryset',
            'changelist_view',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteListadoQueryMixin, nombre),
                nombre,
            )
