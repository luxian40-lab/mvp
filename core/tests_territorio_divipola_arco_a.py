"""Arco A: resolver_territory_id y enrich en escritura nueva."""

from django.test import TestCase

from core.agentes.event_engine import publicar_evento, registrar_senal_territorial
from core.models import EventOutbox, SenalTerritorial
from core.territorio.divipola import resolver_territory_id


class ResolverTerritoryIdTests(TestCase):
    def test_medellin_antioquia(self):
        self.assertEqual(resolver_territory_id('Medellín', 'Antioquia'), '05001')

    def test_sin_municipio_no_inventa(self):
        self.assertEqual(resolver_territory_id('', 'Antioquia'), '')
        self.assertEqual(resolver_territory_id('   ', None), '')

    def test_municipio_desconocido_vacio(self):
        tid = resolver_territory_id('PuebloQueNoExisteXYZ', 'Antioquia')
        self.assertEqual(tid, '')


class EnrichEscrituraTests(TestCase):
    def test_publicar_evento_rellena_desde_municipio(self):
        row = publicar_evento(
            event_type='system.arco_a_test',
            payload={'k': 1},
            municipio='Medellín',
            departamento='Antioquia',
        )
        self.assertEqual(row.territory_id, '05001')
        self.assertTrue(EventOutbox.objects.filter(pk=row.pk).exists())

    def test_publicar_sin_municipio_sin_tid(self):
        row = publicar_evento(event_type='system.arco_a_vacio', payload={})
        self.assertEqual(row.territory_id, '')

    def test_registrar_senal_desde_municipio(self):
        senal = registrar_senal_territorial(
            tipo='salud.sintoma.diarrea',
            municipio='Medellín',
            departamento='Antioquia',
            fuente='test_arco_a',
        )
        self.assertEqual(senal.territory_id, '05001')
        self.assertTrue(SenalTerritorial.objects.filter(pk=senal.pk).exists())
