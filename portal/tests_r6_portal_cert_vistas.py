"""Certificados vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from portal import views
from portal import certificados_vistas


class CertificadosMismoObjetoTests(SimpleTestCase):
    def test_portal_certificados_es_el_mismo_objeto(self):
        self.assertIs(
            views.portal_certificados,
            certificados_vistas.portal_certificados,
        )