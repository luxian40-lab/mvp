"""Una respuesta nueva vence la cola de burbujas del turno anterior."""
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from core.lineas.entrega_generacion import (
    abrir_turno_entrega,
    entrega_vigente,
    generacion_actual,
)


class EntregaGeneracionTests(SimpleTestCase):
    def test_un_turno_nuevo_vence_la_cola_anterior(self):
        abrir_turno_entrega('whatsapp:+573026480629')
        gen = generacion_actual('573026480629')
        self.assertTrue(entrega_vigente('573026480629', gen))
        abrir_turno_entrega('+573026480629')
        self.assertFalse(entrega_vigente('573026480629', gen))

    def test_sin_generacion_la_tarea_vieja_sigue(self):
        abrir_turno_entrega('573009990001')
        self.assertTrue(entrega_vigente('573009990001', None))
        self.assertTrue(entrega_vigente('573009990001', 0))


class EntregaMarcadaObsoletaTests(TestCase):
    @patch('core.lineas.envio._enviar_partes_marcadas')
    def test_la_cola_no_manda_si_la_persona_ya_escribio(self, partes):
        from core.tareas.webhooks import continuar_entrega_marcada_async

        abrir_turno_entrega('573026480629')
        vieja = generacion_actual('573026480629')
        abrir_turno_entrega('573026480629')
        continuar_entrega_marcada_async.run(
            'meta',
            texto='[MULTI_MSG]hola[SEP][DELAY:2][SEP]video',
            desde_idx=2,
            to='573026480629',
            generacion=vieja,
        )
        partes.assert_not_called()
