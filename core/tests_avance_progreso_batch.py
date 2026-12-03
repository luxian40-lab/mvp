"""Batch avance: paridad con porcentaje_avance y sin N+1 en listados portal."""
from unittest.mock import patch

from django.test import TestCase

from core.analitica.avance_progreso import mapa_porcentaje_avance
from core.models import Cliente, Curso, Estudiante, Modulo, ModuloCompletado, ProgresoEstudiante
from portal.exports import filas_reenganche_sin_modulo
from portal.uso_plataforma import contar_en_curso_avance_real, uso_plataforma


class MapaPorcentajeAvanceTests(TestCase):
    def setUp(self):
        self.org = Cliente.objects.create(
            nombre='BatchOrg',
            contacto_principal='A',
            email='batch@test.com',
            telefono='573009990400',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='C batch', cliente=self.org, activo=True)
        self.m1 = Modulo.objects.create(
            curso=self.curso, numero=1, titulo='M1', publicado_wa=True,
        )
        self.m2 = Modulo.objects.create(
            curso=self.curso, numero=2, titulo='M2', publicado_wa=True,
        )
        self.est = Estudiante.objects.create(
            nombre='Est', cedula='4001', telefono='573001400401', cliente=self.org, activo=True,
        )
        self.prog = ProgresoEstudiante.objects.create(
            estudiante=self.est, curso=self.curso, completado=False,
        )
        ModuloCompletado.objects.create(progreso=self.prog, modulo=self.m1)

    def test_mapa_coincide_con_metodo_instancia(self):
        esperado = self.prog.porcentaje_avance()
        mapa = mapa_porcentaje_avance([self.prog.pk])
        self.assertEqual(mapa[self.prog.pk], esperado)
        self.assertEqual(esperado, 50)

    def test_completado_devuelve_100_sin_consultas_extra(self):
        self.prog.completado = True
        self.prog.save(update_fields=['completado'])
        mapa = mapa_porcentaje_avance([self.prog.pk])
        self.assertEqual(mapa[self.prog.pk], 100)


class PortalListadoSinPorcentajeAvanceTests(TestCase):
    def setUp(self):
        self.org = Cliente.objects.create(
            nombre='ListOrg',
            contacto_principal='A',
            email='list@test.com',
            telefono='573009990401',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='C list', cliente=self.org, activo=True)
        Modulo.objects.create(curso=self.curso, numero=1, titulo='M1', publicado_wa=True)
        self.est = Estudiante.objects.create(
            nombre='Lista', cedula='4011', telefono='573001401401', cliente=self.org, activo=True,
        )
        ProgresoEstudiante.objects.create(estudiante=self.est, curso=self.curso)

    @patch.object(ProgresoEstudiante, 'porcentaje_avance', side_effect=AssertionError('N+1 porcentaje_avance'))
    def test_filas_reenganche_no_llama_porcentaje_avance_en_bucle(self, _mock):
        filas = filas_reenganche_sin_modulo(self.org, modulo_objetivo=2)
        self.assertEqual(len(filas), 1)
        self.assertIn('avance_pct', filas[0])


class EnCursoParidadOpsTests(TestCase):
    def setUp(self):
        from django.utils import timezone

        self.org = Cliente.objects.create(
            nombre='Paridad',
            contacto_principal='A',
            email='par@test.com',
            telefono='573009990402',
            activo=True,
        )
        curso = Curso.objects.create(nombre='C', cliente=self.org, activo=True)
        est = Estudiante.objects.create(
            nombre='E', cedula='4021', telefono='573001402401', cliente=self.org, activo=True,
        )
        ProgresoEstudiante.objects.create(
            estudiante=est, curso=curso, completado=False,
            fecha_ultimo_avance=timezone.now(),
        )

    def test_contar_en_curso_coincide_con_uso_plataforma(self):
        uso = uso_plataforma(self.org)
        self.assertEqual(contar_en_curso_avance_real(self.org), uso['en_curso'])