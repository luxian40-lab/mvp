"""Listados admin: orden y columnas operativas (Cliente / Estudiante / Curso / Módulo)."""

from django.contrib.admin.sites import site
from django.test import SimpleTestCase

from core.admin.clientes import ClienteAdmin
from core.admin.cursos import CursoAdmin, ModuloAdmin
from core.admin.estudiantes import (
    EstadoCrmEstudianteFilter,
    EstudianteAdmin,
    SinAvanzarEstudianteFilter,
)
from core.admin._common import CursosEstudianteFilter, EstudianteSinProgresoFilter
from core.models import Cliente, Curso, Estudiante, Modulo


class AdminListadosOrdenTests(SimpleTestCase):
    def test_cliente_orden_y_columnas(self):
        adm = ClienteAdmin(Cliente, site)
        self.assertEqual(adm.ordering, ('nombre',))
        self.assertIn('nombre', adm.list_display)
        self.assertIn('activo', adm.list_display)
        self.assertIn('plan_linea_meta', adm.list_display)
        self.assertIn('estudiantes_activos', adm.list_display)
        self.assertIn('cursos_asignados', adm.list_display)
        self.assertEqual(len(adm.list_display), 6)
        self.assertEqual(adm.list_display_links, ('nombre',))
        self.assertNotIn('mapa_cobertura_rapido', adm.list_display)
        self.assertTrue(adm.compressed_fields)
        self.assertNotIn('fecha_registro', adm.list_display)
        self.assertNotIn('numero_meta_badge', adm.list_display)

    def test_cliente_fieldsets_avanzados_colapsados(self):
        adm = ClienteAdmin(Cliente, site)
        by_title = {fs[0]: fs[1] for fs in adm.fieldsets}
        self.assertNotIn('classes', by_title['Datos y logo'])
        self.assertIn('logo_url', by_title['Datos y logo']['fields'])
        self.assertNotIn('plan_linea_meta', by_title['Datos y logo']['fields'])
        self.assertIn('mapa_cobertura_rapido', by_title['Datos y logo']['fields'])
        self.assertIn('plan_linea_meta', by_title['Plan línea Meta']['fields'])
        self.assertIn('tab', by_title['Plan línea Meta'].get('classes', ()))
        plan_help = by_title['Plan línea Meta'].get('description') or ''
        self.assertIn('OP1', str(plan_help))
        self.assertIn('OP2', str(plan_help))
        self.assertIn('OP3', str(plan_help))
        wa_help = str(by_title['WhatsApp'].get('description') or '')
        self.assertIn('Estado de líneas', wa_help)
        self.assertIn('Líneas en base', wa_help)
        for title in (
            'Plan línea Meta',
            'Portal y acceso',
            'Aula Aprende',
            'WhatsApp',
            'WhatsApp avanzado',
            'Certificados y drip',
            'Ventanas por fechas',
            'Nat e IA',
        ):
            self.assertIn('tab', by_title[title].get('classes', ()))
        self.assertNotIn('twilio_auth_token', by_title['Datos y logo']['fields'])
        self.assertIn('twilio_auth_token', by_title['WhatsApp avanzado']['fields'])

    def test_cliente_columnas_plan_y_fallos_en_listado(self):
        adm = ClienteAdmin(Cliente, site)
        org = Cliente(nombre='Coop', plan_linea_meta='curso_asesor', activo=True)
        plan_html = str(adm.plan_linea_meta(org))
        self.assertIn('OP1', plan_html)
        org_sin = Cliente(nombre='Vacía', plan_linea_meta='', activo=True)
        self.assertIn('Sin plan', str(adm.plan_linea_meta(org_sin)))
        org.n_fallos_hoy = 2
        org.n_estudiantes_act = 5
        est_html = str(adm.estudiantes_activos(org))
        self.assertIn('Fallos hoy', est_html)
        self.assertIn('2', est_html)

    def test_cliente_logo_thumb_usa_clase_css(self):
        adm = ClienteAdmin(Cliente, site)
        org = Cliente(nombre='Cenipalma', logo_url='')
        html = str(adm.logo_thumb(org))
        self.assertIn('eki-id-thumb-list', html)
        self.assertIn('C', html)
        org.logo_url = 'https://example.com/l.png'
        html = str(adm.logo_thumb(org))
        self.assertIn('eki-id-thumb-list', html)
        self.assertIn('https://example.com/l.png', html)

    def test_estudiante_orden_y_columnas(self):
        adm = EstudianteAdmin(Estudiante, site)
        self.assertEqual(adm.ordering, ('cliente__nombre', 'nombre'))
        self.assertEqual(
            adm.list_display,
            (
                'crm_estudiante',
                'crm_organizacion',
                'crm_plan',
                'crm_curso',
                'crm_estado_chat_espejo',
                'crm_estados_linea',
                'crm_estado',
                'crm_actividad',
            ),
        )
        self.assertTrue(adm.list_fullwidth)
        self.assertIsNone(adm.list_display_links)
        self.assertNotIn('cedula_formateada', adm.list_display)
        self.assertNotIn('telefono_formateado', adm.list_display)
        self.assertNotIn('cursos_inscritos', adm.list_display)
        self.assertNotIn('activo', adm.list_display)
        self.assertNotIn('conversacion_link', adm.list_display)
        self.assertNotIn('municipio', adm.list_display)
        self.assertNotIn('fecha_registro', adm.list_display)
        self.assertIn('cedula', adm.search_fields)
        self.assertTrue(adm.list_filter_submit)
        self.assertEqual(
            adm.list_filter,
            (
                CursosEstudianteFilter,
                'cliente',
                SinAvanzarEstudianteFilter,
                EstadoCrmEstudianteFilter,
                EstudianteSinProgresoFilter,
            ),
        )
        self.assertEqual(adm.list_select_related, ('cliente',))
        self.assertEqual(adm.actions[0], 'asignar_a_grupo_accion')
        self.assertIn('Buscar por nombre', adm.search_help_text)

    def test_curso_listado_compacto(self):
        adm = CursoAdmin(Curso, site)
        self.assertLessEqual(len(adm.list_display), 6)
        self.assertIn('nombre', adm.list_display)
        self.assertIn('cliente_nombre', adm.list_display)
        self.assertIn('activo', adm.list_display)
        self.assertNotIn('docs_rag_count', adm.list_display)
        self.assertNotIn('tiene_formulario_gei', adm.list_display)
        self.assertNotIn('usar_agentes_ia', adm.list_display)

    def test_modulo_orden_y_columnas(self):
        adm = ModuloAdmin(Modulo, site)
        self.assertEqual(adm.ordering, ['curso__nombre', 'numero'])
        self.assertEqual(adm.list_filter[0], 'curso__cliente')
        self.assertLessEqual(len(adm.list_display), 6)
        self.assertIn('org_nombre', adm.list_display)
        self.assertIn('module_builder_link', adm.list_display)
        self.assertNotIn('contenido_preview', adm.list_display)
        self.assertNotIn('tiene_pregunta', adm.list_display)
        self.assertNotIn('curso', adm.list_filter)
        self.assertEqual(
            [cls.__name__ for cls in adm.inlines],
            ['SeccionModuloInline', 'PasoModuloInline'],
        )
        self.assertIn('curso', adm.list_select_related)
        self.assertIn('curso__cliente', adm.list_select_related)

    def test_campana_listado_logo_y_seis_columnas(self):
        from core.admin.campanas import CampanaAdmin
        from core.models import Campana

        adm = CampanaAdmin(Campana, site)
        self.assertLessEqual(len(adm.list_display), 6)
        self.assertIn('logo_thumb', adm.list_display)
        self.assertIn('nombre', adm.list_display)
