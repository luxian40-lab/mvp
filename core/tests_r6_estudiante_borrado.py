"""Borrado seguro vive en mixin; acciones del admin sin cambiar."""
from django.test import SimpleTestCase

from core.admin.estudiante_borrado import EstudianteBorradoMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteBorradoMismoObjetoTests(SimpleTestCase):
    def test_los_metodos_de_borrado_son_el_mixin(self):
        for nombre in ('delete_model', 'delete_queryset', 'eliminar_estudiantes_seguro'):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteBorradoMixin, nombre),
                nombre,
            )

    def test_actions_incluye_eliminar_estudiantes_seguro(self):
        self.assertEqual(
            EstudianteAdmin.actions,
            [
                'asignar_a_grupo_accion',
                'asignar_cliente_masivo',
                'inscribir_curso_masivo',
                'exportar_estudiantes_por_curso',
                'exportar_seleccion_ligera',
                'enviar_mensaje_masivo',
                'enviar_anuncio_grupal',
                'invitar_a_grupo_whatsapp',
                'eliminar_estudiantes_seguro',
            ],
        )