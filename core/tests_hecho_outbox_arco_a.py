"""Arco A: contrato emitir_hecho_outbox (territory_id + idempotencia)."""

from django.test import TestCase

from core.analitica.hecho_outbox import emitir_hecho_outbox
from core.models import EventOutbox


class EmitirHechoOutboxTests(TestCase):
    def test_rellena_territory_desde_municipio(self):
        row = emitir_hecho_outbox(
            event_type='system.arco_a_hecho',
            payload={'k': 1},
            municipio='Medellín',
            departamento='Antioquia',
            pii_class='internal',
        )
        self.assertEqual(row.territory_id, '05001')
        self.assertEqual(row.event_type, 'system.arco_a_hecho')
        self.assertEqual(row.pii_class, 'internal')

    def test_sin_municipio_no_inventa_tid(self):
        row = emitir_hecho_outbox(event_type='system.arco_a_vacio', payload={})
        self.assertEqual(row.territory_id, '')

    def test_idempotencia_misma_clave(self):
        a = emitir_hecho_outbox(
            event_type='aprendizaje.paso',
            payload={'n': 1},
            idempotency_key='telemetria:fixture-1',
        )
        b = emitir_hecho_outbox(
            event_type='aprendizaje.paso',
            payload={'n': 2},
            idempotency_key='telemetria:fixture-1',
        )
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(a.event_id, b.event_id)
        self.assertEqual(EventOutbox.objects.filter(event_type='aprendizaje.paso').count(), 1)

    def test_event_type_requerido(self):
        with self.assertRaises(ValueError):
            emitir_hecho_outbox(event_type='  ', payload={})
