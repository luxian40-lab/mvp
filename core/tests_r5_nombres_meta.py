"""R5: claridad de nombres Meta — sin twilio_* nuevo en raíz; API preferida canal."""
from pathlib import Path

from django.test import SimpleTestCase


class NombresMetaTests(SimpleTestCase):
    def test_no_hay_twilio_en_raiz_de_core(self):
        raiz = Path(__file__).resolve().parent
        sueltos = sorted(p.name for p in raiz.glob('twilio_*.py'))
        self.assertEqual(
            sueltos,
            [],
            'Producto nuevo no añade core/twilio_*.py; va en core.canal.*',
        )

    def test_es_modo_twilio_es_alias_de_solo_cursos(self):
        from core.lineas.variante import es_modo_twilio, es_solo_cursos

        self.assertIs(es_modo_twilio, es_modo_twilio)
        self.assertEqual(es_modo_twilio(None), es_solo_cursos(None))

    def test_canal_exporta_api_preferida(self):
        import core.canal as canal

        self.assertTrue(callable(canal.enviar_whatsapp))
        self.assertTrue(callable(canal.phone_ids_meta))
        self.assertTrue(callable(canal.salida_por_phone_id))
        self.assertEqual(canal.CANAL_META, 'meta')

    def test_sender_se_pide_desde_lineas_no_desde_canal(self):
        import core.canal as canal
        from core.lineas.sender import sender_de_linea

        self.assertFalse(hasattr(canal, 'sender_de_linea'))
        self.assertTrue(callable(sender_de_linea))

    def test_el_alias_delega_en_solo_cursos(self):
        import inspect

        from core.lineas.variante import es_modo_twilio

        self.assertIn('return es_solo_cursos(phone_id)', inspect.getsource(es_modo_twilio))

    def test_el_producto_no_llama_el_alias(self):
        raiz = Path(__file__).resolve().parent
        culpables = []
        for path in raiz.rglob('*.py'):
            rel = path.relative_to(raiz).as_posix()
            if 'test' in path.name or rel == 'lineas/variante.py':
                continue
            if rel.startswith('canal/twilio'):
                continue
            if 'es_modo_twilio' in path.read_text(encoding='utf-8'):
                culpables.append(rel)
        self.assertEqual(culpables, [])
