"""Alta y ficha de edición viven en un mixin; EstudianteAdmin debe compartir los mismos métodos."""
from django.test import SimpleTestCase

from core.admin.estudiante_ficha import EstudianteFichaMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteFichaMismoObjetoTests(SimpleTestCase):
    def test_la_ficha_es_el_mixin(self):
        for nombre in (
            'get_fieldsets',
            'save_model',
            'get_urls',
            'get_actions_list',
            'get_form',
            'get_autocomplete_fields',
            'formfield_for_foreignkey',
            'get_changeform_initial_data',
            'importar_varios_excel',
            'alta_contexto_view',
            'alta_documento_view',
            'alta_telefono_view',
            'changeform_view',
            'change_view',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteFichaMixin, nombre),
                nombre,
            )
