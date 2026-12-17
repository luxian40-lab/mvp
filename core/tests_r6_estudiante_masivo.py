"""Acciones masivas viven en un mixin; EstudianteAdmin debe compartir los mismos métodos."""
from django.test import SimpleTestCase

from core.admin.estudiante_masivo import EstudianteMasivoMixin
from core.admin.estudiantes import EstudianteAdmin


class EstudianteMasivoMismoObjetoTests(SimpleTestCase):
    def test_las_acciones_masivas_son_el_mixin(self):
        for nombre in (
            'asignar_cliente_masivo',
            'inscribir_curso_masivo',
            'asignar_a_grupo_accion',
        ):
            self.assertIs(
                getattr(EstudianteAdmin, nombre),
                getattr(EstudianteMasivoMixin, nombre),
                nombre,
            )

    def test_actions_sin_cambio(self):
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
