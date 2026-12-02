"""Tests Parte 0 (dominios) y Parte 1 (dashboard canónico)."""

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from core.domains.analytics.metricas import calcular_semaforo
from core.domains.dashboard import (
    API_TIPO_ALIASES,
    DASHBOARD_DEFAULT_TAB,
    LEGACY_DASHBOARD_REDIRECTS,
    resolve_dashboard_tab,
    resolve_learning_section,
)
from core.domains.learning.checkpoints import debe_activar_checkpoint_reto_ia
from core.domains.registry import DOMAIN_REGISTRY, get_domain


class DomainRegistryTests(SimpleTestCase):
    def test_registry_incluye_dominios_clave(self):
        self.assertIn('learning', DOMAIN_REGISTRY)
        self.assertIn('analytics', DOMAIN_REGISTRY)
        self.assertIn('agents_commercial', DOMAIN_REGISTRY)

    def test_get_domain_desconocido(self):
        self.assertIsNone(get_domain('inventado'))

    def test_facade_checkpoints_alineada_con_manual(self):
        self.assertFalse(debe_activar_checkpoint_reto_ia(1, 5, True))
        self.assertTrue(debe_activar_checkpoint_reto_ia(3, 5, True))

    def test_facade_metricas_semaforo(self):
        self.assertEqual(calcular_semaforo(85, 80), 'verde')


class DashboardTabResolverTests(SimpleTestCase):
    def test_aliases_legacy_a_canonicos(self):
        self.assertEqual(DASHBOARD_DEFAULT_TAB, 'portfolio')
        self.assertEqual(resolve_dashboard_tab('portfolio'), 'portfolio')
        self.assertEqual(resolve_dashboard_tab('resumen'), 'executive')
        self.assertEqual(resolve_dashboard_tab('reportes'), 'learning')
        self.assertEqual(resolve_dashboard_tab('auditoria'), 'ai_ops')
        self.assertEqual(resolve_dashboard_tab('metricas_nati'), 'commercial')
        self.assertEqual(resolve_dashboard_tab('retencion'), 'retencion')
        self.assertEqual(resolve_dashboard_tab('embudo'), 'learning')
        self.assertEqual(resolve_dashboard_tab(None), 'portfolio')
        self.assertEqual(resolve_dashboard_tab(''), 'portfolio')

    def test_learning_section_desde_tab_legacy(self):
        self.assertEqual(resolve_learning_section('reportes', None), 'reportes')
        self.assertEqual(resolve_learning_section('metricas_empresa', None), 'metricas_empresa')
        self.assertEqual(resolve_learning_section('learning', 'videos'), 'videos')

    def test_api_tipo_aliases(self):
        self.assertEqual(API_TIPO_ALIASES['learning'], 'metricas_empresa')
        self.assertEqual(API_TIPO_ALIASES['commercial'], 'metricas_nati')


@override_settings(SECURE_SSL_REDIRECT=False)
class LegacyDashboardRedirectTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_user(
            username='staff-dash',
            password='test-pass-123',
            is_staff=True,
        )
        self.client = Client()
        self.client.force_login(self.staff)

    def test_redirect_metrics_a_ai_ops(self):
        resp = self.client.get(reverse('dashboard_metrics'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('tab=ai_ops', resp['Location'])

    def test_redirect_reportes_a_learning(self):
        resp = self.client.get(reverse('dashboard_reportes_avanzados'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('tab=learning', resp['Location'])
        self.assertIn('section=reportes', resp['Location'])

    def test_redirect_gerencial_a_executive(self):
        resp = self.client.get(reverse('dashboard_gerencial'))
        self.assertEqual(resp.status_code, 302)
        self.assertIn('tab=executive', resp['Location'])

    def test_legacy_map_completo(self):
        self.assertIn('dashboard_antiguo', LEGACY_DASHBOARD_REDIRECTS)
        self.assertIn('dashboard_analytics', LEGACY_DASHBOARD_REDIRECTS)

    def test_dashboard_sin_query_abre_portfolio(self):
        resp = self.client.get(reverse('dashboard_unificado'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['tab_actual'], 'portfolio')
        self.assertIsNotNone(resp.context.get('ops_portfolio'))
        html = resp.content.decode()
        self.assertIn('Portfolio', html)
        self.assertIn('ops-ana', html)
        self.assertIn('eki_analitica.css', html)
        self.assertIn('v=20261201f', html)
        self.assertIn('exportar=excel', html)
        self.assertIn('exportar=pdf', html)
        self.assertIn('--eki-card: var(--eki-box-bg', html)
        self.assertIn('Activos 7 días · NS', html)
        self.assertIn('data-row', html)
        self.assertNotIn('<style>\n  .ops-ana', html)
        self.assertNotIn('id="tab-resumen" class="tab-content active"', html)
        self.assertNotIn('Inicio = pulso del día', html)
        from pathlib import Path

        css = Path('static/admin/css/eki_analitica.css').read_text(encoding='utf-8')
        self.assertIn('--eki-box-bg', css)
        self.assertIn('data-eki-tone', css)
        self.assertNotIn('background: #fff', css)
        self.assertNotIn('background: #ffffff', css)
        # Contrato JS: salir de Portfolio exige location.assign (SSR); no dejar capas pegadas.
        self.assertIn("const enPortfolio = normalizeTab(tabActual) === 'portfolio'", html)
        self.assertIn('if (enPortfolio)', html)
        self.assertIn('window.location.assign', html)
        self.assertIn('function tabUsaResumenLive', html)
        self.assertIn("|| 'portfolio'", html)

    def test_resumen_data_portfolio_no_arma_pulso(self):
        """El poll de pulso en tab portfolio no debe fingir KPIs executive."""
        resp = self.client.get(reverse('dashboard_unificado_resumen_data') + '?tab=portfolio')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {})

    def test_dashboard_tab_executive_sigue_pulso(self):
        resp = self.client.get(reverse('dashboard_unificado') + '?tab=executive')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['tab_actual'], 'executive')
        html = resp.content.decode()
        self.assertIn('id="tab-resumen" class="tab-content active"', html)
        self.assertIn('id="pulso-kpi"', html)
        self.assertIn('id="kpi-nps"', html)
        self.assertIn('<details class="pulso-mas-datos"', html)
        self.assertNotIn('<details class="pulso-mas-datos" open', html)

    def test_dashboard_cliente_abre_glance(self):
        from core.models import Cliente

        org = Cliente.objects.create(
            nombre='GlanceOrg',
            contacto_principal='G',
            email='glance@test.com',
            telefono='573009990401',
            activo=True,
        )
        resp = self.client.get(
            reverse('dashboard_unificado') + f'?tab=portfolio&cliente={org.pk}'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['tab_actual'], 'portfolio')
        self.assertIsNotNone(resp.context.get('ops_glance'))
        self.assertIsNone(resp.context.get('ops_portfolio'))
        html = resp.content.decode()
        self.assertIn('Glance', html)
        ctx = resp.context.get('ops_glance')
        self.assertIn('chart_data', ctx)
        self.assertIn('chart_options', ctx)
        if ctx['serie_chart']['labels']:
            self.assertTrue(ctx['chart_data'])
            self.assertIn('Activos por mes', html)
        self.assertIn('Portfolio (todos)', html)
        self.assertIn('Centro de Éxito', html)
        self.assertIn(f'?tab=learning&amp;cliente={org.pk}', html)
        ce_url = ctx['ce_url']
        self.assertTrue(
            ce_url in html or ce_url.replace('&', '&amp;') in html,
            msg='enlace a Centro de Éxito (retención)',
        )

    def test_dashboard_tab_learning_y_retencion_exploracion(self):
        resp_learning = self.client.get(reverse('dashboard_unificado') + '?tab=learning')
        self.assertEqual(resp_learning.status_code, 200)
        self.assertEqual(resp_learning.context['tab_actual'], 'learning')
        html_l = resp_learning.content.decode()
        self.assertIn('ops-ana__explore-job', html_l)
        self.assertIn('¿Cómo va el programa / curso?', html_l)

        resp_ret = self.client.get(reverse('dashboard_unificado') + '?tab=retencion')
        self.assertEqual(resp_ret.status_code, 200)
        self.assertEqual(resp_ret.context['tab_actual'], 'retencion')
        html_r = resp_ret.content.decode()
        self.assertIn('id="tab-retencion" class="tab-content active"', html_r)
        self.assertIn('¿A quién contacto hoy?', html_r)

    def test_dashboard_executive_no_es_default(self):
        resp = self.client.get(reverse('dashboard_unificado') + '?tab=executive')
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn('¿KPI filtrable y Excel para junta?', html)
        resp_home = self.client.get(reverse('dashboard_unificado'))
        self.assertEqual(resp_home.context['tab_actual'], 'portfolio')
