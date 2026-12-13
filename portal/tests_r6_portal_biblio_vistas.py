"""Biblioteca vive en otro módulo; views.py sigue exportando el mismo objeto."""
from django.test import SimpleTestCase

from portal import views
from portal import biblioteca_vistas


class BibliotecaMismoObjetoTests(SimpleTestCase):
    def test_nombres_publicos_son_el_mismo_objeto(self):
        nombres = (
            'portal_biblioteca',
            'portal_biblioteca_crear',
            'portal_biblioteca_editar',
            'portal_biblioteca_reindexar',
            'portal_biblioteca_reindexar_todo',
            'portal_biblioteca_subida_masiva',
        )
        for nombre in nombres:
            self.assertIs(
                getattr(views, nombre),
                getattr(biblioteca_vistas, nombre),
                nombre,
            )