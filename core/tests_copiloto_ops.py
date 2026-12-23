from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.analitica.copiloto_ops import _mask_tel, responder_copiloto, snapshot_ops
from core.models import WhatsappLog
from mvp_project.staticfiles_storage import EkiManifestStaticFilesStorage


class ManifestNoTumbaTests(TestCase):
    def test_strict_off(self):
        self.assertFalse(EkiManifestStaticFilesStorage.manifest_strict)


class CopilotoOpsTests(TestCase):
    def test_mask(self):
        self.assertEqual(_mask_tel('573026480629'), '…0629')

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='')
    def test_snapshot_cuenta_63021(self):
        WhatsappLog.objects.create(
            telefono='573001112233',
            tipo='SENT',
            estado='undelivered',
            canal='twilio',
            error_detalle='63021 Unable to process',
        )
        snap = snapshot_ops(horas=24)
        self.assertGreaterEqual(snap['n_63021'], 1)
        self.assertEqual(snap['ejemplos_fallos'][0]['tel'], '…2233')
        self.assertIn('programas_vitrina', snap)
        self.assertEqual(len(snap['programas_vitrina']), 5)
        self.assertIn('63021', snap['codigos_twilio'])
        self.assertIn('131047', snap['codigos_twilio'])
        self.assertIn('admin_hsm', snap)
        self.assertIn('editor', snap['admin_hsm']['preview_campana'].lower())
        self.assertIn('Twilio solo entrega', snap['admin_hsm']['canal'])
        self.assertIn('admin_hoy', snap)
        self.assertIn('inicio', snap['admin_hoy'])
        self.assertIn('module_builder_beta', snap['admin_hoy'])

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='', OPENAI_API_KEY='')
    def test_reglas_sin_openai(self):
        out = responder_copiloto('¿Qué falló?')
        self.assertEqual(out['fuente'], 'reglas')
        self.assertIn('envíos', out['respuesta'].lower())
        self.assertIn('producción', out['respuesta'].lower())
        self.assertIn('meta', out['respuesta'].lower())
        self.assertIn('131047', out['respuesta'])

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='', OPENAI_API_KEY='')
    def test_reglas_programas_y_codigo(self):
        out = responder_copiloto('¿Qué programas hay? 63021')
        self.assertIn('riendas', out['respuesta'].lower())
        self.assertIn('63021', out['respuesta'])

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='', OPENAI_API_KEY='')
    def test_reglas_preview_hsm(self):
        out = responder_copiloto('¿La preview de plantilla es el HSM?')
        txt = out['respuesta'].lower()
        self.assertIn('editor', txt)
        self.assertIn('campanameta', txt)

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='', OPENAI_API_KEY='')
    def test_reglas_canal_meta(self):
        out = responder_copiloto('¿El curso sale por Meta o por Twilio?')
        txt = out['respuesta'].lower()
        self.assertIn('meta', txt)
        self.assertIn('código de aula', txt)

    @override_settings(TWILIO_ACCOUNT_SID='', TWILIO_AUTH_TOKEN='', OPENAI_API_KEY='')
    def test_reglas_inicio_vs_analitica_y_builder(self):
        out = responder_copiloto('¿Inicio o analítica? Module Builder')
        txt = out['respuesta'].lower()
        self.assertIn('pulso', txt)
        self.assertIn('dashboard', txt)
        self.assertIn('builder', txt)

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_view_staff_redirige_a_inicio(self):
        User = get_user_model()
        u = User.objects.create_user('ops', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(u)
        r = self.client.get(reverse('copiloto_ops'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/admin/?copiloto=1', r.url)

    @override_settings(
        SECURE_SSL_REDIRECT=False,
        TWILIO_ACCOUNT_SID='',
        TWILIO_AUTH_TOKEN='',
        OPENAI_API_KEY='',
    )
    def test_ask_json(self):
        User = get_user_model()
        u = User.objects.create_user('ops2', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(u)
        r = self.client.post(
            reverse('copiloto_ask'),
            data='{"pregunta":"¿Qué falló?"}',
            content_type='application/json',
        )
        self.assertEqual(r.status_code, 200)
        payload = r.json()
        self.assertTrue(payload['ok'])
        self.assertIn('envíos', payload['respuesta'].lower())

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_header_tiene_chat(self):
        User = get_user_model()
        User.objects.create_user('ops3', password='x', is_staff=True, is_superuser=True)
        self.client.force_login(User.objects.get(username='ops3'))
        r = self.client.get('/admin/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'eki-copiloto-drawer')
        self.assertContains(r, 'eki_copiloto_chat.js')
        self.assertContains(r, 'código de aula')
        self.assertContains(r, '¿Cómo creo una plantilla Meta?')
