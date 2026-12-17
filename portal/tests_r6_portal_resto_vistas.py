"""El resto de pantallas del portal vive en otros módulos; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase
from django.urls import reverse

from portal import views
from portal import views_conversaciones
from portal import views_cuenta
from portal import views_conocimiento
from portal import views_gamificacion
from portal import views_hubs
from portal import views_reportes


class RestoMismoObjetoTests(SimpleTestCase):
    def test_vistas_son_el_mismo_objeto(self):
        pares = (
            (views_reportes, 'portal_reportes'),
            (views_hubs, 'portal_soporte_hub'),
            (views_hubs, 'portal_configuracion'),
            (views_gamificacion, 'portal_gamificacion'),
            (views_conversaciones, 'portal_conversaciones'),
            (views_conversaciones, 'portal_timeline'),
            (views_cuenta, 'portal_usuarios'),
            (views_cuenta, 'portal_empleabilidad'),
            (views_cuenta, 'suscripcion_vencida'),
            (views_cuenta, 'portal_suscripcion'),
            (views_cuenta, 'perfil_organizacion'),
            (views_cuenta, 'portal_feedback'),
            (views_conocimiento, 'portal_conocimiento'),
        )
        for modulo, nombre in pares:
            self.assertIs(getattr(views, nombre), getattr(modulo, nombre), nombre)

    def test_rutas_siguen_vivas(self):
        self.assertEqual(reverse('portal_reportes'), '/portal/reportes/')
        self.assertEqual(reverse('portal_soporte'), '/portal/soporte/')
        self.assertEqual(reverse('portal_configuracion'), '/portal/configuracion/')
        self.assertEqual(reverse('portal_gamificacion'), '/portal/gamificacion/')
        self.assertEqual(reverse('portal_conversaciones'), '/portal/conversaciones/')
        self.assertEqual(reverse('portal_timeline'), '/portal/timeline/')
        self.assertEqual(reverse('portal_usuarios'), '/portal/usuarios/')
        self.assertEqual(reverse('portal_empleabilidad'), '/portal/empleabilidad/')
        self.assertEqual(reverse('portal_vencida'), '/portal/suscripcion-vencida/')
        self.assertEqual(reverse('portal_suscripcion'), '/portal/suscripcion/')
        self.assertEqual(reverse('portal_perfil'), '/portal/perfil/')
        self.assertEqual(reverse('portal_feedback'), '/portal/feedback/')
        self.assertEqual(reverse('portal_conocimiento'), '/portal/conocimiento/')
        self.assertEqual(reverse('portal_login'), '/portal/login/')
        self.assertEqual(reverse('portal_dashboard'), '/portal/dashboard/')
