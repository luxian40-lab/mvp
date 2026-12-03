"""Slice 2 claridad Unfold: Organización — plan fuera de Datos y logo."""

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.admin.clientes import ClienteAdmin
from core.models import Cliente


class ClienteAdminSlice2Tests(TestCase):
    def test_plan_vacio_se_guarda_igual(self):
        org = Cliente.objects.create(
            nombre='Org sin plan',
            contacto_principal='Ops',
            email='ops@eki.test',
            telefono='573001111111',
            plan_linea_meta='',
            activo=True,
        )
        org.nombre = 'Org sin plan ok'
        org.save()
        org.refresh_from_db()
        self.assertEqual(org.plan_linea_meta, '')

    def test_datos_y_logo_sin_plan_en_fieldset(self):
        adm = ClienteAdmin(Cliente, site)
        by_title = {fs[0]: fs[1] for fs in adm.fieldsets}
        self.assertNotIn('plan_linea_meta', by_title['Datos y logo']['fields'])
        self.assertEqual(by_title['Plan línea Meta']['fields'], ('plan_linea_meta',))
        help_txt = str(by_title['Plan línea Meta'].get('description') or '')
        self.assertIn('OP1 — 1 curso al mes + asesor (60 preguntas)', help_txt)
        self.assertIn('OP3 — asesor, 60 preguntas al mes', help_txt)

    def test_change_form_muestra_pestana_plan(self):
        User = get_user_model()
        user = User.objects.create_superuser(
            username='slice2_org',
            email='slice2@eki.test',
            password='x',
        )
        self.client.force_login(user)
        org = Cliente.objects.create(
            nombre='Org ficha',
            contacto_principal='Ops',
            email='ficha@eki.test',
            telefono='573002222222',
            plan_linea_meta='',
            activo=True,
        )
        resp = self.client.get(reverse('admin:core_cliente_change', args=[org.pk]))
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode('utf-8', errors='replace')
        self.assertIn('Plan línea Meta', body)
        self.assertIn('Estado de líneas', body)
        self.assertIn('Líneas en base', body)
