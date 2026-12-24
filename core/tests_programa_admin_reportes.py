"""Reportes admin trae la franja Programa del portal; NPS no se mueve a Inicio/eki."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from core.models import Cliente, Estudiante


@override_settings(SECURE_SSL_REDIRECT=False)
class ProgramaEnReportesAdminTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user('prog-staff', password='x', is_staff=True)
        self.client = Client()
        self.client.force_login(self.staff)
        self.org = Cliente.objects.create(
            nombre='Org Programa',
            contacto_principal='C',
            email='prog@example.com',
            telefono='573009991101',
        )
        Estudiante.objects.create(
            cedula='PROG0001',
            nombre='Ana',
            telefono='573001401101',
            cliente=self.org,
            activo=True,
        )

    def test_dashboard_learning_y_pulso_no_nameerror(self):
        # Regresión prod: llamada a _cursos_selector_analitica sin definir → 500.
        for qs in (
            '?tab=learning&section=reportes',
            f'?tab=learning&section=reportes&cliente={self.org.id}',
            '?tab=executive',
        ):
            resp = self.client.get(reverse('dashboard_unificado') + qs)
            self.assertEqual(resp.status_code, 200, qs)

    def test_sin_org_pide_elegir(self):
        resp = self.client.get(reverse('dashboard_unificado') + '?tab=learning&section=reportes')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn('Elija una', html)
        self.assertNotIn('id="programa-kpi"', html)
        self.assertIsNone(resp.context.get('programa_uso'))

    def test_con_org_muestra_kpi_portal_sin_nps_en_reportes(self):
        url = reverse('dashboard_unificado') + f'?tab=learning&section=reportes&cliente={self.org.id}'
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertIsNotNone(resp.context['programa_uso'])
        self.assertEqual(resp.context['programa_uso']['registrados'], 1)
        html = resp.content.decode()
        self.assertIn('id="programa-kpi"', html)
        self.assertIn('Registrados', html)
        self.assertIn('prog-kpi__label">Tasa de no inicio', html)
        self.assertIn('prog-kpi__label">En curso (avance real)', html)
        self.assertNotIn('prog-kpi__label">Abandono', html)
        # NPS del programa no se pinta aquí; sigue en Pulso.
        self.assertNotIn('prog-kpi__label">NPS', html)
        self.assertIn('NPS en Pulso', html)

    def test_grupo_acota_kpi_igual_que_la_ficha(self):
        from core.analitica.models_extras import GrupoEstudiantes

        fuera = Estudiante.objects.create(
            cedula='PROG0002',
            nombre='Luis',
            telefono='573001401102',
            cliente=self.org,
            activo=True,
        )
        grupo = GrupoEstudiantes.objects.create(
            nombre='Norte programa',
            cliente=self.org,
            activo=True,
        )
        dentro = Estudiante.objects.get(cedula='PROG0001')
        dentro.grupos.add(grupo)

        toda = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=reportes&cliente={self.org.id}'
        )
        self.assertEqual(toda.context['programa_uso']['registrados'], 2)

        uno = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=reportes&cliente={self.org.id}&grupo={grupo.pk}'
        )
        self.assertEqual(uno.status_code, 200)
        self.assertEqual(uno.context['grupo_filtro'], grupo.pk)
        self.assertEqual(uno.context['programa_uso']['registrados'], 1)
        self.assertEqual(uno.context['programa_cursos']['total']['registrados'], 1)
        html = uno.content.decode()
        self.assertIn('prog-kpi__value">1</span>', html)
        self.assertNotIn(fuera.nombre, html)

        otra = Cliente.objects.create(
            nombre='Otra Programa',
            contacto_principal='O',
            email='otra-prog@example.com',
            telefono='573009991102',
        )
        ajeno = GrupoEstudiantes.objects.create(
            nombre='Ajeno programa',
            cliente=otra,
            activo=True,
        )
        cruzado = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=reportes&cliente={self.org.id}&grupo={ajeno.pk}'
        )
        self.assertEqual(cruzado.context['programa_uso']['registrados'], 0)

    def test_inicio_eki_no_tiene_nps(self):
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        source = (root / 'templates' / 'admin' / 'partials' / 'eki_panel_exec.html').read_text(
            encoding='utf-8'
        )
        self.assertNotIn('NPS', source)
        self.assertNotIn('kpi-nps', source)
