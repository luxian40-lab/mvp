from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils import timezone

from core.analitica.conversaciones_service import construir_contexto_inbox
from core.models import Cliente, Estudiante, WhatsappLog
from portal.middleware import PORTAL_SESSION_KEY
from portal.models import PortalUsuario


class ConversacionesServiceTests(TestCase):
    def setUp(self):
        self.cliente_a = Cliente.objects.create(
            nombre='Org A',
            contacto_principal='A',
            email='a@test.com',
            telefono='573001100010',
            activo=True,
        )
        self.cliente_b = Cliente.objects.create(
            nombre='Org B',
            contacto_principal='B',
            email='b@test.com',
            telefono='573001100011',
            activo=True,
        )
        self.est_a = Estudiante.objects.create(
            cedula='9001', nombre='Ana Org A', telefono='573111100001', cliente=self.cliente_a,
        )
        self.est_b = Estudiante.objects.create(
            cedula='9002', nombre='Bob Org B', telefono='573111100002', cliente=self.cliente_b,
        )
        WhatsappLog.objects.create(
            telefono=self.est_a.telefono, mensaje='Hola desde A', tipo='INCOMING', estudiante=self.est_a,
        )
        WhatsappLog.objects.create(
            telefono=self.est_b.telefono, mensaje='Hola desde B', tipo='INCOMING', estudiante=self.est_b,
        )

    def test_filtro_por_org_fijo_portal(self):
        ctx = construir_contexto_inbox(org_fijo=self.cliente_a)
        self.assertEqual(ctx['total_contactos'], 1)
        self.assertFalse(ctx['mostrar_filtro_clientes'])
        self.assertEqual(ctx['org_nombre'], 'Org A')

    def test_mensajes_sin_truncar(self):
        largo = 'Linea uno\nLinea dos ' + ('x' * 500)
        WhatsappLog.objects.create(
            telefono=self.est_a.telefono, mensaje=largo, tipo='INCOMING', estudiante=self.est_a,
        )
        ctx = construir_contexto_inbox(
            org_fijo=self.cliente_a,
            estudiante_id=self.est_a.id,
            telefono=self.est_a.telefono,
        )
        self.assertTrue(ctx['mensajes'])
        self.assertIn('Linea dos', ctx['mensajes'][-1]['mensaje'])


class PortalConversacionesVistaTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Portal Conv',
            contacto_principal='X',
            email='pc@test.com',
            telefono='573001100012',
            activo=True,
            portal_productos='cursos',
        )
        self.est = Estudiante.objects.create(
            cedula='9010', nombre='Joven Chat', telefono='573111100010', cliente=self.cliente,
        )
        WhatsappLog.objects.create(
            telefono=self.est.telefono,
            mensaje='Mensaje portal',
            tipo='INCOMING',
            estudiante=self.est,
        )
        user = User.objects.create_user('conv_portal', password='pass1234')
        PortalUsuario.objects.create(user=user, organizacion=self.cliente, rol='admin')
        self.http = Client()
        session = self.http.session
        session[PORTAL_SESSION_KEY] = PortalUsuario.objects.get(user=user).pk
        session.save()

    def test_portal_conversaciones_solo_su_org(self):
        r = self.http.get('/portal/conversaciones/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Joven Chat')
        self.assertContains(r, 'Mensaje portal')
        self.assertContains(r, 'wa-inbox')

    def test_portal_conversaciones_chat_directo(self):
        r = self.http.get(f'/portal/conversaciones/?estudiante={self.est.pk}')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Mensaje portal')


class AdminConversacionesVistaTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre='Admin Conv Org',
            contacto_principal='Y',
            email='ac@test.com',
            telefono='573001100020',
            activo=True,
        )
        self.est_a = Estudiante.objects.create(
            cedula='9020', nombre='Linea Uno', telefono='573111100020', cliente=self.cliente,
        )
        self.est_b = Estudiante.objects.create(
            cedula='9021', nombre='Linea Dos', telefono='573111100021', cliente=self.cliente,
        )
        WhatsappLog.objects.create(
            telefono=self.est_a.telefono,
            mensaje='Hola L1',
            tipo='INCOMING',
            estudiante=self.est_a,
            phone_id='pid-test-linea-1',
        )
        WhatsappLog.objects.create(
            telefono=self.est_b.telefono,
            mensaje='Hola L2',
            tipo='INCOMING',
            estudiante=self.est_b,
            phone_id='pid-test-linea-2',
        )
        self.staff = User.objects.create_user('staff_conv', password='pass1234', is_staff=True)
        self.http = Client()
        self.http.login(username='staff_conv', password='pass1234')

    def test_admin_conversaciones_200_staff(self):
        r = self.http.get('/admin/conversaciones/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'wa-inbox')

    def test_admin_conversaciones_header_marca_eki(self):
        r = self.http.get('/admin/conversaciones/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'wa-admin-top')
        self.assertContains(r, '#5F3A6E')
        self.assertContains(r, '#9A6CAC')
        self.assertContains(r, 'placeholder="Teléfono o nombre"')
        self.assertContains(r, '/admin/dashboard/?tab=commercial')
        self.assertContains(r, '/admin/dashboard/?tab=retencion')
        self.assertNotContains(r, 'background: #1e1b24')

    @patch('core.campanas.plantilla_meta_editor.lineas_disponibles')
    def test_admin_conversaciones_filtro_linea_phone_id(self, mock_lineas):
        mock_lineas.return_value = [
            ('pid-test-linea-1', 'Línea test 1'),
            ('pid-test-linea-2', 'Línea test 2'),
        ]
        r = self.http.get('/admin/conversaciones/?linea=pid-test-linea-1')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'filtroLineaAdmin')
        self.assertContains(r, 'Todas las líneas')
        self.assertContains(r, 'Linea Uno')
        self.assertNotContains(r, 'Linea Dos')
