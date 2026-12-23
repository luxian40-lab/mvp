"""G4: wrapper LLM diferido; flag off no encola."""
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from core.conversacion.llm_diferido import (
    MARCA_RESPUESTA_DIFERIDA,
    completar_chat_o_diferir,
    es_respuesta_diferida,
)


class LlmDiferidoFlagOffTests(SimpleTestCase):
    @override_settings(EKI_LLM_RESPUESTA_DIFERIDA=False)
    @patch('core.agentes.openai_compat.completar_chat', return_value='hola')
    @patch('core.tasks.ejecutar_llm_turno_whatsapp_async.delay')
    def test_flag_apagado_llama_sync_y_no_encola(self, delay, completar):
        out = completar_chat_o_diferir(
            MagicMock(), 'gpt-5-mini', [{'role': 'user', 'content': 'x'}], 100,
            telefono='573001', agente='coach',
        )
        self.assertEqual(out, 'hola')
        completar.assert_called_once()
        delay.assert_not_called()
        self.assertFalse(es_respuesta_diferida(out))


class LlmDiferidoFlagOnTests(SimpleTestCase):
    @override_settings(EKI_LLM_RESPUESTA_DIFERIDA=True)
    @patch('core.agentes.openai_compat.completar_chat', return_value='hola')
    @patch('core.tasks.ejecutar_llm_turno_whatsapp_async.delay')
    def test_flag_prendido_encola_y_devuelve_marca(self, delay, completar):
        out = completar_chat_o_diferir(
            MagicMock(), 'gpt-5-mini', [{'role': 'user', 'content': 'x'}], 100,
            telefono='573001', agente='coach',
            from_number='57300999', post_asesor=True, body='cómo vendo',
            derivado=True, agente_secundario='ventas',
        )
        self.assertEqual(out, MARCA_RESPUESTA_DIFERIDA)
        completar.assert_not_called()
        delay.assert_called_once()
        kwargs = delay.call_args.kwargs
        self.assertTrue(kwargs['post_asesor'])
        self.assertEqual(kwargs['body'], 'cómo vendo')
        self.assertEqual(kwargs['from_number'], '57300999')
        self.assertTrue(kwargs['derivado'])
        self.assertEqual(kwargs['agente_secundario'], 'ventas')
        self.assertTrue(es_respuesta_diferida(out))

    @override_settings(EKI_LLM_RESPUESTA_DIFERIDA=True)
    @patch('core.agentes.openai_compat.completar_chat', return_value='hola')
    @patch('core.tasks.ejecutar_llm_turno_whatsapp_async.delay')
    def test_encola_la_linea_del_turno(self, delay, completar):
        from core.canal.sandbox_canal import salida_por_phone_id

        with salida_por_phone_id('1477762615411333'):
            completar_chat_o_diferir(
                MagicMock(), 'gpt-5-mini', [{'role': 'user', 'content': 'x'}], 100,
                telefono='573001', agente='ia_campo',
                from_number='57300999', post_asesor=True, body='cómo está el café',
            )
        delay.assert_called_once()
        self.assertEqual(delay.call_args.kwargs['phone_id'], '1477762615411333')
        completar.assert_not_called()


class LlmTurnoAsyncPostAsesorTests(SimpleTestCase):
    @override_settings(OPENAI_API_KEY='sk-test')
    @patch('core.lineas.principal.asesores.finalizar_turno_asesor_llm')
    @patch('core.agentes.openai_compat.completar_chat', return_value='Respuesta LLM')
    @patch('core.conversacion.locks.telefono_lock')
    def test_tarea_con_post_asesor_usa_finalizar(self, lock, completar, finalizar):
        from contextlib import nullcontext

        lock.return_value = nullcontext()
        finalizar.return_value = True
        from core.tasks import ejecutar_llm_turno_whatsapp_async

        ejecutar_llm_turno_whatsapp_async.run(
            modelo='gpt-5-mini',
            messages=[{'role': 'user', 'content': 'x'}],
            max_out=100,
            telefono='573001110001',
            agente='ventas',
            from_number='573009990001',
            post_asesor=True,
            body='cómo vendo',
            derivado=False,
            agente_secundario='',
        )
        completar.assert_called_once()
        finalizar.assert_called_once()
        kw = finalizar.call_args.kwargs
        self.assertEqual(kw['texto'], 'Respuesta LLM')
        self.assertEqual(kw['body'], 'cómo vendo')
        self.assertEqual(kw['agente'], 'ventas')

    @override_settings(OPENAI_API_KEY='sk-test')
    @patch('core.lineas.principal.asesores.finalizar_turno_asesor_llm')
    @patch('core.agentes.openai_compat.completar_chat', return_value='Respuesta LLM')
    @patch('core.conversacion.locks.telefono_lock')
    def test_tarea_asesor_sale_por_la_linea_guardada(self, lock, completar, finalizar):
        from contextlib import nullcontext

        from core.canal.sandbox_canal import phone_id_de_salida
        from core.tasks import ejecutar_llm_turno_whatsapp_async

        lock.return_value = nullcontext()
        visto = {}

        def _finalizar(**kwargs):
            visto['pid'] = phone_id_de_salida()
            return True

        finalizar.side_effect = _finalizar
        ejecutar_llm_turno_whatsapp_async.run(
            modelo='gpt-5-mini',
            messages=[{'role': 'user', 'content': 'x'}],
            max_out=100,
            telefono='573001110001',
            agente='ia_campo',
            from_number='573009990001',
            post_asesor=True,
            body='cómo está el café',
            derivado=False,
            agente_secundario='',
            phone_id='1477762615411333',
        )
        completar.assert_called_once()
        finalizar.assert_called_once()
        self.assertEqual(visto['pid'], '1477762615411333')

    @override_settings(OPENAI_API_KEY='sk-test')
    @patch('core.lineas.envio.enviar_sandbox')
    @patch('core.agentes.openai_compat.completar_chat', return_value='Respuesta LLM')
    @patch('core.conversacion.locks.telefono_lock')
    def test_tarea_sin_post_asesor_sale_por_la_linea_guardada(self, lock, completar, enviar):
        from contextlib import nullcontext

        from core.canal.sandbox_canal import phone_id_de_salida
        from core.tasks import ejecutar_llm_turno_whatsapp_async

        lock.return_value = nullcontext()
        visto = {}

        def _enviar(*args, **kwargs):
            visto['pid'] = phone_id_de_salida()
            return {'success': True}

        enviar.side_effect = _enviar
        ejecutar_llm_turno_whatsapp_async.run(
            modelo='gpt-5-mini',
            messages=[{'role': 'user', 'content': 'x'}],
            max_out=100,
            telefono='573001110001',
            agente='llm_diferido',
            from_number='573009990001',
            post_asesor=False,
            phone_id='1477762615411333',
        )
        enviar.assert_called_once()
        self.assertEqual(visto['pid'], '1477762615411333')
