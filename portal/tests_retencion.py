"""Tests panel de retención / Centro de Éxito (portal)."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core.models import Cliente, Curso, Estudiante, Modulo, ModuloCompletado, ProgresoEstudiante
from core.certificados.models_certificados import Certificado
from portal.middleware import PORTAL_SESSION_KEY
from portal.models import PortalUsuario
from portal.retencion_service import analitica_retencion_portal
from portal.agente_retencion import responder_agente_retencion
from portal.centro_exito import RIESGO_ALTO, _nivel_riesgo


class RetencionServiceTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Coop Retención',
            contacto_principal='A',
            email='ret@test.com',
            telefono='573001111001',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='Curso Ret', cliente=self.cliente, activo=True)
        self.m1 = Modulo.objects.create(
            curso=self.curso, numero=1, titulo='Intro', descripcion='', contenido='c',
        )
        self.m2 = Modulo.objects.create(
            curso=self.curso, numero=2, titulo='Avanzado', descripcion='', contenido='c',
        )
        self.est_ok = Estudiante.objects.create(
            cedula='ret1',
            nombre='Activo Uno',
            telefono='573001111002',
            cliente=self.cliente,
            estado_chat='ACTIVO',
        )
        self.est_inactivo = Estudiante.objects.create(
            cedula='ret2',
            nombre='Inactivo Dos',
            telefono='573001111003',
            cliente=self.cliente,
            estado_chat='ACTIVO',
        )
        self.est_habeas = Estudiante.objects.create(
            cedula='ret3',
            nombre='Sin Habeas',
            telefono='573001111004',
            cliente=self.cliente,
            estado_chat='ESPERANDO_HABEAS_DATA',
        )
        self.prog_ok = ProgresoEstudiante.objects.create(
            estudiante=self.est_ok,
            curso=self.curso,
            modulo_actual=self.m2,
            fecha_ultimo_avance=timezone.now(),
        )
        self.prog_inactivo = ProgresoEstudiante.objects.create(
            estudiante=self.est_inactivo,
            curso=self.curso,
            modulo_actual=self.m1,
            fecha_ultimo_avance=timezone.now() - timedelta(days=12),
        )
        ProgresoEstudiante.objects.create(
            estudiante=self.est_habeas,
            curso=self.curso,
        )
        ModuloCompletado.objects.create(progreso=self.prog_ok, modulo=self.m1)
        ModuloCompletado.objects.create(progreso=self.prog_ok, modulo=self.m2)
        ModuloCompletado.objects.create(progreso=self.prog_inactivo, modulo=self.m1)
        ProgresoEstudiante.objects.filter(pk=self.prog_inactivo.pk).update(
            fecha_ultimo_avance=timezone.now() - timedelta(days=12),
        )

    def test_parte_3_cuenta_personas_distintas(self):
        otro = Curso.objects.create(nombre='Otro ret', cliente=self.cliente, activo=True)
        ProgresoEstudiante.objects.create(estudiante=self.est_ok, curso=otro)
        data = analitica_retencion_portal(self.cliente, force=True)
        self.assertEqual(data['personas'], 3)
        self.assertEqual(data['embudo'][0]['etiqueta'], 'Personas')
        self.assertEqual(data['embudo'][0]['cantidad'], 3)
        self.assertEqual(data['embudo_vivo'][0]['cantidad'], 3)
        self.assertGreater(data['kpis']['inscritos'], data['personas'])

    def test_kpis_inscritos_activos_inactivos(self):
        data = analitica_retencion_portal(self.cliente, curso_id=self.curso.pk, force=True)
        self.assertEqual(data['kpis']['inscritos'], 3)
        self.assertEqual(data['kpis']['activos'], 1)
        self.assertEqual(data['kpis']['inactivos'], 2)

    def test_curso_general_de_la_org_arma_el_embudo(self):
        general = Curso.objects.create(nombre='General eki', cliente=None, activo=True)
        g1 = Modulo.objects.create(
            curso=general, numero=1, titulo='G1', descripcion='', contenido='c',
        )
        Modulo.objects.create(
            curso=general, numero=2, titulo='G2', descripcion='', contenido='c',
        )
        prog = ProgresoEstudiante.objects.create(
            estudiante=self.est_ok,
            curso=general,
            modulo_actual=g1,
            fecha_ultimo_avance=timezone.now(),
        )
        ModuloCompletado.objects.create(progreso=prog, modulo=g1)
        ajeno = Cliente.objects.create(
            nombre='Otra org',
            contacto_principal='Z',
            email='otra-ret@test.com',
            telefono='573009999001',
            activo=True,
        )
        ajeno_data = analitica_retencion_portal(ajeno, curso_id=general.pk, force=True)
        self.assertIsNone(ajeno_data['curso'])
        self.assertTrue(ajeno_data['requiere_curso_para_modulos'])
        data = analitica_retencion_portal(self.cliente, curso_id=general.pk, force=True)
        self.assertEqual(data['curso'].pk, general.pk)
        modulos = [p for p in data['embudo'] if p.get('tipo') == 'modulo']
        self.assertEqual(len(modulos), 2)
        self.assertTrue(data['mapa_abandono'])

    def test_embudo_modulos_y_abandono(self):
        data = analitica_retencion_portal(self.cliente, curso_id=self.curso.pk, force=True)
        modulos_embudo = [p for p in data['embudo'] if p.get('tipo') == 'modulo']
        self.assertEqual(len(modulos_embudo), 2)
        self.assertEqual(modulos_embudo[0]['cantidad'], 2)
        self.assertEqual(modulos_embudo[1]['cantidad'], 1)
        self.assertIsNotNone(data['kpis']['modulo_mayor_abandono'])
        self.assertEqual(data['kpis']['modulo_mayor_abandono']['modulo_numero'], 1)

    def test_certificado_en_kpis(self):
        Certificado.objects.create(
            estudiante=self.est_ok,
            curso=self.curso,
            calificacion_final=85,
            fecha_inicio=timezone.localdate(),
            emitido=True,
        )
        data = analitica_retencion_portal(self.cliente, curso_id=self.curso.pk, force=True)
        self.assertEqual(data['kpis']['certificados'], 1)

    def test_score_riesgo_y_mapa(self):
        data = analitica_retencion_portal(self.cliente, curso_id=self.curso.pk, force=True)
        self.assertIn('riesgo', data)
        self.assertGreaterEqual(data['riesgo']['resumen']['alto'], 1)
        # Sin avance + muchos días sin actividad → alto
        todos = data['riesgo']['alto'] + data['riesgo']['medio']
        habeas = next((a for a in todos if a['nombre'] == 'Sin Habeas'), None)
        self.assertIsNotNone(habeas)
        self.assertEqual(habeas['nivel'], RIESGO_ALTO)
        self.assertTrue(habeas.get('wa_url', '').startswith('https://wa.me/'))
        self.assertTrue(habeas['razones'])
        self.assertGreaterEqual(habeas['probabilidad_terminar'], 5)
        self.assertTrue(data['mapa_abandono'])
        self.assertTrue(data['embudo_vivo'])
        listo = next(p for p in data['embudo_vivo'] if 'listo' in p['etiqueta'].lower())
        self.assertEqual(listo['fuente'], 'telemetria')
        self.assertIn('definicion', listo)
        self.assertTrue(data['curva_abandono'])
        self.assertTrue(data['recomendaciones'])

    def test_nivel_umbrales(self):
        self.assertEqual(_nivel_riesgo(10), 'bajo')
        self.assertEqual(_nivel_riesgo(40), 'medio')
        self.assertEqual(_nivel_riesgo(70), 'alto')

    def test_agente_reglas(self):
        data = analitica_retencion_portal(self.cliente, curso_id=self.curso.pk, force=True)
        with self.settings(OPENAI_API_KEY=''):
            out = responder_agente_retencion('¿Quiénes están en riesgo alto?', data)
        self.assertEqual(out['fuente'], 'reglas')
        self.assertIn('riesgo', out['respuesta'].lower())


@override_settings(
    SECURE_SSL_REDIRECT=False,
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class RetencionPortalViewTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Coop Portal Ret',
            contacto_principal='B',
            email='retp@test.com',
            telefono='573002222001',
            activo=True,
            fecha_fin_suscripcion='2099-12-31',
            portal_productos='cursos',
        )
        self.user = User.objects.create_user('retportal', password='x')
        self.pu = PortalUsuario.objects.create(
            user=self.user, organizacion=self.cliente, rol='admin',
        )
        self.http = Client()
        s = self.http.session
        s[PORTAL_SESSION_KEY] = self.pu.pk
        s.save()
        self.curso = Curso.objects.create(nombre='C', cliente=self.cliente, activo=True)

    def test_retencion_carga(self):
        r = self.http.get('/portal/retencion/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Centro de Éxito')
        self.assertContains(r, 'Riesgo alto')

    def test_retencion_requiere_modulo_cursos(self):
        self.cliente.portal_productos = 'nat'
        self.cliente.save(update_fields=['portal_productos'])
        r = self.http.get('/portal/retencion/')
        self.assertIn(r.status_code, (302, 403))

    def test_agente_endpoint(self):
        r = self.http.post(
            '/portal/retencion/agente/',
            data='{"pregunta":"¿Qué hacer hoy?","curso":%d}' % self.curso.pk,
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn('respuesta', body)
