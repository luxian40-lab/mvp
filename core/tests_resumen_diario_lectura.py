"""Tests P7 slice 2: lectura de ResumenDiarioCurso en paneles."""

from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from core.analitica.models_resumen_diario import ResumenDiarioCurso
from core.analitica.resumen_diario_lectura import obtener_kpis_curso, obtener_kpis_panel_agregado
from core.analitica.resumen_diario_service import fecha_resumen_ultimo_dia_cerrado
from core.models import Cliente, Curso, Modulo
from portal.retencion_service import analitica_retencion_portal


class ResumenDiarioLecturaTests(TestCase):
    def setUp(self):
        self.cli = Cliente.objects.create(
            nombre='Lectura Org',
            contacto_principal='A',
            email='lec@test.com',
            telefono='573009990001',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='Curso Lect', cliente=self.cli, activo=True)
        Modulo.objects.create(curso=self.curso, numero=1, titulo='M1', descripcion='', contenido='c')
        self.fecha = fecha_resumen_ultimo_dia_cerrado()

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=False)
    def test_flag_off_no_consulta_modelo(self):
        with patch.object(ResumenDiarioCurso.objects, 'filter', wraps=ResumenDiarioCurso.objects.filter) as m:
            self.assertIsNone(obtener_kpis_curso(self.cli.pk, self.curso.pk))
            m.assert_not_called()

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    def test_flag_on_con_fila_usa_resumen(self):
        ResumenDiarioCurso.objects.create(
            fecha=self.fecha,
            cliente=self.cli,
            curso=self.curso,
            inscritos=77,
            onboarding=60,
            empezaron=40,
        )
        kpis = obtener_kpis_curso(self.cli.pk, self.curso.pk, fecha=self.fecha)
        self.assertEqual(kpis['fuente'], 'resumen')
        self.assertEqual(kpis['inscritos'], 77)
        self.assertEqual(kpis['onboarding'], 60)
        self.assertEqual(kpis['empezaron'], 40)

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    @patch('core.tareas.analitica.resumen_diario_cliente')
    def test_flag_on_sin_fila_vivo_y_delay(self, task_mock: MagicMock):
        kpis = obtener_kpis_curso(self.cli.pk, self.curso.pk, fecha=self.fecha)
        self.assertEqual(kpis['fuente'], 'vivo')
        self.assertEqual(kpis['inscritos'], 0)
        task_mock.delay.assert_called_once_with(self.cli.pk, self.fecha.isoformat())

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=False)
    def test_retencion_flag_off_no_consulta_resumen_modelo(self):
        with patch.object(ResumenDiarioCurso.objects, 'filter', wraps=ResumenDiarioCurso.objects.filter) as m:
            analitica_retencion_portal(self.cli, curso_id=self.curso.pk, force=True)
            m.assert_not_called()

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    def test_retencion_flag_on_fila_sembrada_kpi_inscritos(self):
        ResumenDiarioCurso.objects.create(
            fecha=self.fecha,
            cliente=self.cli,
            curso=self.curso,
            inscritos=99,
            onboarding=80,
            empezaron=50,
        )
        data = analitica_retencion_portal(self.cli, curso_id=self.curso.pk, force=True)
        self.assertEqual(data['kpis']['inscritos'], 99)
        self.assertEqual(data['embudo'][0]['cantidad'], 99)

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=False)
    def test_panel_agregado_flag_off_sin_consulta(self):
        self.assertIsNone(obtener_kpis_panel_agregado())
        with patch.object(ResumenDiarioCurso.objects, 'filter', wraps=ResumenDiarioCurso.objects.filter) as m:
            self.assertIsNone(obtener_kpis_panel_agregado())
            m.assert_not_called()

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    def test_panel_agregado_flag_on_suma_fila(self):
        ResumenDiarioCurso.objects.create(
            fecha=self.fecha,
            cliente=self.cli,
            curso=self.curso,
            inscritos=12,
            mensajes_entrantes=3,
            mensajes_salientes=2,
            certificados=1,
        )
        kpis = obtener_kpis_panel_agregado(fecha=self.fecha)
        self.assertEqual(kpis['fuente'], 'resumen')
        self.assertEqual(kpis['inscritos'], 12)
        self.assertEqual(kpis['mensajes_entrantes'], 3)
        self.assertEqual(kpis['mensajes_salientes'], 2)
        self.assertEqual(kpis['certificados_dia'], 1)

    @override_settings(EKI_RESUMEN_DIARIO_ENABLED=True)
    @patch('core.tareas.analitica.resumen_diario_cliente')
    def test_panel_agregado_sin_fila_vivo_y_delay(self, task_mock: MagicMock):
        kpis = obtener_kpis_panel_agregado(fecha=self.fecha)
        self.assertEqual(kpis['fuente'], 'vivo')
        task_mock.delay.assert_called_with(self.cli.pk, self.fecha.isoformat())