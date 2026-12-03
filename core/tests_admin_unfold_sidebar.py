# -*- coding: utf-8 -*-
"""Slice 1 PLAN_ADMIN_UNFOLD_CLARIDAD: títulos y enlaces del sidebar Unfold."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_str

from core.admin.lineas import LineaWhatsappAdmin
from mvp_project.unfold_admin import UNFOLD

User = get_user_model()


def _sidebar_groups():
    return (UNFOLD.get('SIDEBAR') or {}).get('navigation') or []


def _items_en_seccion(titulo_seccion: str) -> list[dict]:
    for group in _sidebar_groups():
        if force_str(group.get('title')) == titulo_seccion:
            return list(group.get('items') or [])
    return []


def _item_links(titulo_item: str) -> list[str]:
    hits = []
    for group in _sidebar_groups():
        for item in group.get('items') or []:
            if force_str(item.get('title')) == titulo_item:
                link = item.get('link')
                hits.append(force_str(link) if link is not None else str(link))
    return hits


class UnfoldSidebarSlice1Tests(TestCase):
    def test_mensajeria_distingue_estado_de_lineas_y_lineas_en_base(self):
        self.assertIn('/admin/lineas/', _item_links('Estado de líneas'))
        lw_links = _item_links('Líneas en base')
        self.assertEqual(len(lw_links), 1)
        self.assertEqual(lw_links[0], reverse('admin:core_lineawhatsapp_changelist'))

        titulos_contenido = {force_str(g.get('title')) for g in _sidebar_groups()}
        self.assertNotIn('Contenido', titulos_contenido)

    def test_cursos_y_asesoria_en_secciones_distintas(self):
        cursos = {force_str(i.get('title')) for i in _items_en_seccion('Cursos')}
        self.assertEqual(cursos, {'Cursos', 'Módulos'})

        asesoria = _items_en_seccion('Asesoría')
        titulos = {force_str(i.get('title')) for i in asesoria}
        self.assertIn('Bandeja de revisión', titulos)
        self.assertIn('Laboratorio', titulos)
        self.assertNotIn('Cursos', titulos)

    def test_sistema_tiene_configuracion_global_y_auditoria(self):
        sistema = {force_str(i.get('title')): force_str(i.get('link')) for i in _items_en_seccion('Sistema')}
        self.assertIn('Infraestructura', sistema)
        self.assertEqual(
            sistema['Configuración global'],
            reverse('admin:core_configuracionglobal_changelist'),
        )
        self.assertEqual(
            sistema['Trazas de certificados'],
            reverse('admin:learning_auditlog_changelist'),
        )


@override_settings(SECURE_SSL_REDIRECT=False)
class LineaWhatsappAdminAyudaFlagTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_superuser('lw_admin', 'lw@t.com', 'pass12345')
        self.client = Client()
        self.client.force_login(self.staff)

    def test_fieldset_description_advierte_flag_y_variables(self):
        desc = ''
        for _title, opts in LineaWhatsappAdmin.fieldsets:
            desc = force_str(opts.get('description') or '')
            if desc:
                break
        self.assertIn('EKI_LINEAS_BD_ENABLED', desc)
        self.assertIn('no reemplaza', desc.lower())

    def test_add_muestra_ayuda_del_flag(self):
        r = self.client.get(reverse('admin:core_lineawhatsapp_add'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'EKI_LINEAS_BD_ENABLED')
        self.assertContains(r, 'no reemplaza', html=False)