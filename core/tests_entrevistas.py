"""v1 de eki Entrevistas: motor local, sin WhatsApp ni curso."""
from django.test import SimpleTestCase

from core.entrevistas.banco import DEMO
from core.entrevistas.lenguaje import tiene_palabra_dificil
from core.entrevistas.sesion import abrir
from core.entrevistas.turno import turno


def _conocer(sesion, trabajo='vendedor', exp='sí, vendí empanadas', bien='hablar', vacante='no'):
    sesion, _ = turno(sesion, trabajo)
    sesion, _ = turno(sesion, exp)
    sesion, _ = turno(sesion, bien)
    sesion, msg = turno(sesion, vacante)
    return sesion, msg


class AbrirEntrevistaTests(SimpleTestCase):
    def test_la_primera_burbuja_pide_el_trabajo(self):
        sesion, msg = abrir()
        self.assertEqual(sesion['momento'], 'conocer')
        self.assertIn('trabajo', msg.lower())
        self.assertNotIn('Cuéntame un poco sobre ti', msg)

    def test_una_pregunta_por_turno_en_conocer(self):
        sesion, _ = abrir()
        sesion, msg = turno(sesion, 'vendedor')
        self.assertIn('trabajado antes', msg.lower())
        self.assertNotIn('haces bien', msg.lower())
        self.assertNotIn('/5', msg)


class EntrevistaFlujoTests(SimpleTestCase):
    def test_tras_conocer_empieza_la_entrevista(self):
        sesion, _ = abrir()
        sesion, msg = _conocer(sesion)
        self.assertEqual(sesion['momento'], 'entrevista')
        self.assertIn('practicar una entrevista', msg.lower())
        self.assertIn('cuéntame un poco sobre ti', msg.lower())

    def test_respuesta_general_profundiza_sin_mostrar_nota(self):
        sesion, _ = abrir()
        sesion, _ = _conocer(sesion)
        sesion, _ = turno(
            sesion,
            'Soy Julián y vendí empanadas. Yo cobraba los sábados.',
        )
        sesion, _ = turno(
            sesion,
            'Me llamó la atención porque ya vendí y sé cobrar en la calle.',
        )
        sesion, msg = turno(sesion, 'todo bien')
        self.assertIn('ejemplo concreto', msg.lower())
        self.assertNotIn('/5', msg)
        self.assertNotIn('de 100', msg)
        self.assertEqual(sesion['momento'], 'entrevista')

    def test_respuesta_con_hecho_avanza(self):
        sesion, _ = abrir()
        sesion, _ = _conocer(sesion)
        sesion, _ = turno(sesion, 'Me gusta vender. En la tienda de mi mamá yo cobraba.')
        sesion, msg = turno(
            sesion,
            'Me llamó la atención porque ya vendí empanadas y sé cobrar.',
        )
        self.assertNotIn('ejemplo concreto', msg.lower())
        self.assertIn('orgulloso', msg.lower())

    def test_sin_experiencia_pide_vida_no_dice_no_tienes(self):
        sesion, _ = abrir()
        sesion, msg = _conocer(sesion, exp='no')
        self.assertTrue(sesion['ficha']['sin_experiencia'])
        ids = [spec[0] for spec in sesion['banco']]
        self.assertIn('e_vida', ids)
        juntos = ' '.join(spec[1] for spec in sesion['banco']).lower()
        self.assertNotIn('no tienes experiencia', juntos)
        self.assertIn('responsabilidad', juntos)
        self.assertNotIn('experiencia laboral', msg.lower())

    def test_con_experiencia_no_mete_pregunta_de_vida(self):
        sesion, _ = abrir()
        sesion, _ = _conocer(sesion, exp='sí, vendí empanadas con mi mamá')
        ids = [spec[0] for spec in sesion['banco']]
        self.assertNotIn('e_vida', ids)


class CierreYRepracticaTests(SimpleTestCase):
    def _hasta_cierre(self):
        sesion, _ = abrir()
        for linea in DEMO:
            sesion, msg = turno(sesion, linea)
            if sesion.get('momento') == 'esperar_repractica':
                return sesion, msg
        self.fail('el guion no llegó al cierre')

    def test_el_cierre_trae_tres_y_tres_y_tabla_sin_palabras_dificiles(self):
        sesion, msg = self._hasta_cierre()
        self.assertIn('Lo que hiciste bien', msg)
        self.assertIn('Lo que puedes mejorar', msg)
        self.assertIn('Tu mejor respuesta', msg)
        self.assertIn('Respuesta que debes mejorar', msg)
        self.assertIn('Hablar de sí mismo', msg)
        self.assertIn('/5', msg)
        self.assertIn('de 100', msg)
        self.assertIn('No define tu valor como persona', msg)
        self.assertIn('practicar las dos preguntas', msg.lower())
        self.assertEqual(tiene_palabra_dificil(msg), '')
        for it in sesion['items']:
            self.assertFalse(it.get('abierto'))
            self.assertGreaterEqual(it.get('nota'), 1)
            self.assertLessEqual(it.get('nota'), 5)

    def test_durante_la_entrevista_no_sale_la_nota(self):
        sesion, _ = abrir()
        for linea in DEMO[:8]:
            sesion, msg = turno(sesion, linea)
            if sesion.get('momento') == 'entrevista':
                self.assertNotIn('de 100', msg)
                self.assertNotRegex(msg, r'\b[1-5]/5\b')

    def test_repractica_compara_y_termina(self):
        sesion, _ = self._hasta_cierre()
        sesion, msg = turno(sesion, 'sí')
        self.assertEqual(sesion['momento'], 'repractica')
        self.assertTrue(msg.strip())
        sesion, msg = turno(
            sesion,
            'Yo cobraba, anotaba y devolvía el cambio. Un sábado se acabó el queso, fui a comprar y vendimos todo.',
        )
        self.assertIn('respuesta', msg.lower())
        if sesion.get('momento') == 'repractica':
            sesion, msg = turno(
                sesion,
                'La manguera se dañó. La amarré. El cultivo no se secó. Aprendí a revisarlas cada tarde.',
            )
        self.assertEqual(sesion['momento'], 'fin')
        self.assertIn('suerte', msg.lower())

    def test_salir_en_cualquier_momento(self):
        sesion, _ = abrir()
        sesion, msg = turno(sesion, 'salir')
        self.assertEqual(sesion['momento'], 'fin')
        self.assertIn('cuando quieras', msg.lower())

    def test_menu_no_echa_de_la_entrevista(self):
        sesion, _ = abrir()
        sesion, _ = _conocer(sesion)
        sesion, msg = turno(sesion, 'menú')
        self.assertEqual(sesion['momento'], 'entrevista')
        self.assertNotIn('cuando quieras practicar otra vez', msg.lower())

    def test_basura_en_el_cierre_no_arranca_repractica(self):
        sesion, _ = self._hasta_cierre()
        sesion, msg = turno(sesion, 'asdfgh')
        self.assertEqual(sesion['momento'], 'esperar_repractica')
        self.assertIn('sí', msg.lower())
        self.assertIn('no', msg.lower())

    def test_emoji_no_completa_el_conocer(self):
        sesion, _ = abrir()
        for _ in range(4):
            sesion, msg = turno(sesion, '🙂')
        self.assertEqual(sesion['momento'], 'conocer')
        self.assertIn('un poco más', msg.lower())


class FlagYAislamientoTests(SimpleTestCase):
    def test_el_flag_nace_apagado(self):
        from django.conf import settings

        self.assertFalse(settings.EKI_ENTREVISTAS_ENABLED)

    def test_el_paquete_no_importa_el_webhook(self):
        import core.entrevistas as paquete

        self.assertTrue(hasattr(paquete, 'turno'))
        self.assertNotIn('webhook_twilio', paquete.__dict__)
        self.assertNotIn('sandbox_menu', paquete.__dict__)
