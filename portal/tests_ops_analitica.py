"""Contrato R2 y portfolio/glance de Analítica ops."""
from django.test import SimpleTestCase, TestCase, override_settings

from core.analitica.ops_contrato import (
    METRICAS_OPS,
    claves_glance,
    claves_north_star,
    claves_portfolio,
)
from core.models import Cliente, Curso, Estudiante, NotaCierreCurso, ProgresoEstudiante
from portal.ops_analitica import activos_7d, glance_cliente, portfolio_clientes
from portal.uso_plataforma import uso_plataforma


class OpsContratoTests(SimpleTestCase):
    def test_north_star_y_orden_glance(self):
        self.assertEqual(claves_north_star(), ['activos_7d'])
        self.assertEqual(claves_glance(), claves_portfolio())
        self.assertIn('nps', METRICAS_OPS)
        self.assertIn('promotores', METRICAS_OPS['nps']['formula'])
        self.assertIn('en_curso_avance_real', METRICAS_OPS)
        self.assertEqual(
            METRICAS_OPS['abandono_2s_pct']['denominador'],
            'en_curso_avance_real',
        )


@override_settings(SECURE_SSL_REDIRECT=False)
class OpsPortfolioTests(TestCase):
    def setUp(self):
        self.org = Cliente.objects.create(
            nombre='OpsOrg',
            contacto_principal='A',
            email='ops@test.com',
            telefono='573009990300',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='C1', cliente=self.org, activo=True)
        self.est = Estudiante.objects.create(
            nombre='Ana',
            cedula='300001',
            telefono='573001300301',
            cliente=self.org,
            activo=True,
        )

    def test_portfolio_incluye_org_y_glance_tiene_kpis(self):
        data = portfolio_clientes(limite=10)
        nombres = [f['nombre'] for f in data['filas']]
        self.assertIn('OpsOrg', nombres)
        glance = glance_cliente(self.org)
        self.assertEqual(glance['org_id'], self.org.pk)
        self.assertIn('activos_7d', glance['kpis'])
        self.assertEqual(activos_7d(self.org), glance['kpis']['activos_7d'])
        self.assertIn('labels', glance['serie_chart'])
        self.assertIn('values', glance['serie_chart'])
        self.assertEqual(len(glance['serie_chart']['labels']), len(glance['serie_activos']))
        self.assertIn('headers', data['portfolio_tabla'])
        self.assertIn('rows', data['portfolio_tabla'])
        if glance['serie_chart']['labels']:
            self.assertIn('datasets', glance['chart_data'])

    def test_nps_en_glance_cuando_hay_nota(self):
        ProgresoEstudiante.objects.create(
            estudiante=self.est, curso=self.curso, completado=True,
        )
        NotaCierreCurso.objects.create(
            estudiante=self.est, curso=self.curso, nota=10,
        )
        glance = glance_cliente(self.org)
        self.assertEqual(glance['kpis']['nps'], 100)
        self.assertEqual(glance['kpis']['nps_n'], 1)

    def test_glance_en_curso_misma_fuente_que_uso_plataforma(self):
        from django.utils import timezone

        ProgresoEstudiante.objects.create(
            estudiante=self.est, curso=self.curso, completado=False,
            fecha_ultimo_avance=timezone.now(),
        )
        glance = glance_cliente(self.org)
        uso = uso_plataforma(self.org)
        self.assertEqual(glance['kpis']['en_curso'], uso['en_curso'])
