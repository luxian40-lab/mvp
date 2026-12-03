"""Command palette Unfold (Ctrl+K): modelos buscables y callback Meta."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.admin_vistas.admin_command_search import (
    EKI_COMMAND_SEARCH_MODELS,
    eki_command_search_callback,
)
from core.campanas.models_campana_meta import CampanaMeta, PlantillaMeta


class EkiCommandSearchModelsTests(TestCase):
    def test_campana_twilio_excluida_campana_meta_incluida(self):
        self.assertNotIn('core.Campana', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.CampanaMeta', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.PlantillaMeta', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.LineaWhatsapp', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.AvisoModuloDisponible', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.RecordatorioCurso', EKI_COMMAND_SEARCH_MODELS)
        self.assertIn('core.ConfiguracionGlobal', EKI_COMMAND_SEARCH_MODELS)


class EkiCommandSearchCallbackMetaTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser('pal', 'p@t.com', 'pass12345')
        self.plantilla = PlantillaMeta.objects.create(
            nombre_interno='Palette test',
            categoria='UTILITY',
            idioma='es',
            cuerpo='Hola.',
        )
        self.campana = CampanaMeta.objects.create(
            nombre='Campaña palette QA',
            plantilla=self.plantilla,
        )

    def _results(self, term: str):
        class R:
            user = self.user

        return eki_command_search_callback(R(), term)

    def test_campana_prioriza_meta_sin_twilio(self):
        for term in ('campaña', 'campana'):
            links = [r.link for r in self._results(term)]
            self.assertTrue(
                any('campanameta' in link for link in links),
                msg=f'sin campanameta para {term!r}: {links}',
            )
            self.assertFalse(
                any('/core/campana/' in link and 'campanameta' not in link for link in links),
                msg=f'legado Campana en {term!r}: {links}',
            )

    def test_campana_por_nombre_abre_ficha_meta(self):
        links = [r.link for r in self._results('palette')]
        change = reverse('admin:core_campanameta_change', args=[self.campana.pk])
        self.assertIn(change, links)

    def test_plantilla_aviso_configuracion_shortcuts(self):
        plantilla_links = [r.link for r in self._results('plantilla')]
        self.assertIn(reverse('admin:core_plantillameta_changelist'), plantilla_links)

        aviso_links = [r.link for r in self._results('aviso')]
        self.assertIn(reverse('admin:core_avisomodulodisponible_changelist'), aviso_links)

        cfg_links = [r.link for r in self._results('configuración')]
        self.assertTrue(any('configuracionglobal' in link for link in cfg_links))

        push_links = [r.link for r in self._results('push')]
        self.assertTrue(any('push-estudiantes' in link for link in push_links))