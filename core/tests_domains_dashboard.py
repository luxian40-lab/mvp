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
        self.assertIn('id="crm-analitica"', html)
        self.assertIn('eki_crm_analitica.css', html)
        self.assertIn('eki_crm_analitica.js', html)
        self.assertIn('v=20261222i', html)
        self.assertIn('Secciones de Analítica', html)
        self.assertIn('Cursos y avance', html)
        self.assertIn('tab=retencion', html)
        self.assertIn('exportar=excel', html)
        self.assertIn('exportar=pdf', html)
        self.assertIn('Activos 7 días · NS', html)
        self.assertIn('cargar=1', html)
        self.assertIn('data-row', html)
        self.assertNotIn('id="tab-resumen"', html)
        from pathlib import Path

        css = Path('static/admin/css/eki_crm_analitica.css').read_text(encoding='utf-8')
        self.assertIn('var(--color-base-50)', css)
        self.assertIn('var(--eki-ink', css)
        self.assertNotIn('background: #fff', css)
        self.assertNotIn('background: #ffffff', css)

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
            reverse('dashboard_unificado') + f'?tab=portfolio&cliente={org.pk}&cargar=1'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['tab_actual'], 'portfolio')
        self.assertIsNotNone(resp.context.get('ops_glance'))
        self.assertIsNone(resp.context.get('ops_portfolio'))
        html = resp.content.decode()
        self.assertIn('Toda la organización', html)
        self.assertIn('crm-caja', html)
        self.assertIn('Avance o mensaje en los últimos 7 días.', html)
        ctx = resp.context.get('ops_glance')
        self.assertIn('chart_data', ctx)
        self.assertIn('chart_options', ctx)
        if ctx['serie_chart']['labels']:
            self.assertTrue(ctx['chart_data'])
            self.assertIn('Activos por mes', html)
            self.assertIn('crm-chart', html)
            self.assertIn('maintainAspectRatio', ctx['chart_options'])
        self.assertIn('Todos los clientes', html)
        self.assertIn('Secciones de Analítica', html)
        self.assertIn('Culminación sobre iniciadores', html)
        self.assertIn('cursos_lineas', ctx)
        self.assertIn('Todavía no hay cursos con inscritos.', html)
        self.assertIn('Centro de Éxito', html)
        self.assertIn('Embudo', html)
        self.assertIn(f'?tab=learning&amp;section=embudo&amp;cliente={org.pk}', html)
        self.assertIn('href="#crm-cursos"', html)
        self.assertNotIn(f'?tab=learning&amp;cliente={org.pk}', html)
        ce_url = ctx['ce_url']
        self.assertTrue(
            ce_url in html or ce_url.replace('&', '&amp;') in html,
            msg='enlace a Centro de Éxito (retención)',
        )
        self.assertIn('cobertura', ctx)
        self.assertIn('Cobertura', html)
        self.assertIn('Top municipios', html)

    def test_cliente_muestra_sus_grupos_y_cargar_los_acota(self):
        from core.analitica.models_extras import GrupoEstudiantes
        from core.models import Cliente, Estudiante

        org = Cliente.objects.create(
            nombre='CargaOrg',
            contacto_principal='C',
            email='carga@test.com',
            telefono='573009990501',
            activo=True,
        )
        otra = Cliente.objects.create(
            nombre='OtraCarga',
            contacto_principal='O',
            email='otracarga@test.com',
            telefono='573009990502',
            activo=True,
        )
        norte = GrupoEstudiantes.objects.create(nombre='Norte', cliente=org, activo=True)
        GrupoEstudiantes.objects.create(nombre='Ajeno', cliente=otra, activo=True)
        dentro = Estudiante.objects.create(
            nombre='Dentro', cedula='501001', telefono='573001110501', cliente=org, activo=True,
        )
        Estudiante.objects.create(
            nombre='Fuera', cedula='501002', telefono='573001110502', cliente=org, activo=True,
        )
        dentro.grupos.add(norte)

        espera = self.client.get(reverse('dashboard_unificado') + f'?tab=portfolio&cliente={org.pk}')
        self.assertIsNone(espera.context.get('ops_glance'))
        self.assertIsNone(espera.context.get('ops_portfolio'))
        html = espera.content.decode()
        self.assertIn('Norte', html)
        self.assertNotIn('Ajeno', html)
        self.assertIn('La vista carga sola.', html)

        toda = self.client.get(
            reverse('dashboard_unificado') + f'?tab=portfolio&cliente={org.pk}&cargar=1'
        )
        self.assertEqual(toda.context['ops_glance']['kpis']['registrados'], 2)

        uno = self.client.get(
            reverse('dashboard_unificado') + f'?tab=portfolio&cliente={org.pk}&grupo={norte.pk}&cargar=1'
        )
        self.assertEqual(uno.context['ops_glance']['kpis']['registrados'], 1)
        self.assertIn('Grupo Norte', uno.content.decode())
        self.assertIn('onchange="this.form.submit()"', uno.content.decode())

        ajeno = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=portfolio&cliente={org.pk}&grupo={GrupoEstudiantes.objects.get(nombre="Ajeno").pk}&cargar=1'
        )
        self.assertIsNone(ajeno.context['grupo_filtro'])
        self.assertEqual(ajeno.context['ops_glance']['kpis']['registrados'], 2)

    def test_embudo_es_una_pagina_aparte_de_retencion(self):
        from core.models import Cliente, Curso, Estudiante, Modulo, ProgresoEstudiante

        org = Cliente.objects.create(
            nombre='EmbudoOrg',
            contacto_principal='E',
            email='embudo@test.com',
            telefono='573009990601',
            activo=True,
        )
        curso = Curso.objects.create(nombre='Café', descripcion='c', cliente=org, activo=True)
        modulo = Modulo.objects.create(
            curso=curso, numero=1, titulo='Intro', descripcion='', contenido='c',
        )
        persona = Estudiante.objects.create(
            nombre='Ana', cedula='601001', telefono='573001110601', cliente=org, activo=True,
        )
        ProgresoEstudiante.objects.create(estudiante=persona, curso=curso, modulo_actual=modulo)

        vacio = self.client.get(
            reverse('dashboard_unificado') + f'?tab=learning&section=embudo&cliente={org.pk}'
        )
        self.assertEqual(vacio.status_code, 200)
        html_vacio = vacio.content.decode()
        self.assertIn('id="crm-analitica"', html_vacio)
        self.assertIn('Elija un curso', html_vacio)
        self.assertNotIn('id="tab-retencion"', html_vacio)
        self.assertNotIn('¿A quién contacto hoy?', html_vacio)

        lleno = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=embudo&cliente={org.pk}&curso={curso.pk}'
        )
        html = lleno.content.decode()
        self.assertIn('Dónde están hoy', html)
        self.assertIn('En M1', html)
        self.assertIn('Intro', html)
        self.assertIn('crm-barra', html)
        self.assertIn('No es un embudo de conversión', html)
        self.assertNotIn('id="tab-retencion"', html)

        general = Curso.objects.create(
            nombre='Crea y vende',
            descripcion='c',
            cliente=None,
            activo=True,
            catalogo_menu=True,
        )
        Modulo.objects.create(
            curso=general, numero=1, titulo='Parte 1', descripcion='', contenido='c',
        )
        ProgresoEstudiante.objects.create(estudiante=persona, curso=general)
        general_resp = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=embudo&cliente={org.pk}&curso={general.pk}'
        )
        self.assertEqual(general_resp.status_code, 200)
        self.assertEqual(general_resp.context['curso_filtro'], general.pk)
        html_general = general_resp.content.decode()
        self.assertIn('Dónde están hoy', html_general)
        self.assertIn('Crea y vende', html_general)
        self.assertIn('Parte 1', html_general)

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
        self.assertIn('.filters-bar select[name="grupo"]', html)
        self.assertIn('cargarMetricasEmpresa()', html)
        resp_home = self.client.get(reverse('dashboard_unificado'))
        self.assertEqual(resp_home.context['tab_actual'], 'portfolio')

    def test_metricas_empresa_acepta_cliente_id_y_grupo_id(self):
        from core.analitica.models_extras import GrupoEstudiantes
        from core.models import Cliente, Estudiante

        org = Cliente.objects.create(
            nombre='MetricasOrg',
            contacto_principal='M',
            email='metricas@test.com',
            telefono='573009990701',
            activo=True,
        )
        otra = Cliente.objects.create(
            nombre='OtraMetricas',
            contacto_principal='O',
            email='otrame@test.com',
            telefono='573009990702',
            activo=True,
        )
        grupo = GrupoEstudiantes.objects.create(nombre='Norte metricas', cliente=org, activo=True)
        GrupoEstudiantes.objects.create(nombre='Ajeno metricas', cliente=otra, activo=True)
        persona = Estudiante.objects.create(
            nombre='Dentro metricas',
            cedula='701001',
            telefono='573001110701',
            cliente=org,
            activo=True,
        )
        persona.grupos.add(grupo)

        resp = self.client.get(
            reverse('dashboard_unificado')
            + f'?tab=learning&section=metricas_empresa&cliente_id={org.pk}&grupo_id={grupo.pk}'
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['cliente_filtro'], org.pk)
        self.assertEqual(resp.context['grupo_filtro'], grupo.pk)
        html = resp.content.decode()
        self.assertIn('MetricasOrg', html)
        self.assertIn('Norte metricas', html)
        self.assertNotIn('Ajeno metricas', html)
        self.assertIn(f'value="{org.pk}" selected', html)
