"""Corte G — frase de parte al cerrar módulo (flag EKI_FRASE_PROGRESO_TURNO)."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from core.conversacion.multimsg import MULTI_MSG, SEP


@override_settings(EKI_FRASE_PROGRESO_TURNO=False)
class FraseProgresoFlagOffTests(SimpleTestCase):
    def test_aplicar_con_flag_off_es_identidad(self):
        from core.curso.frase_progreso import aplicar_frase_progreso_al_cerrar_modulo

        mod = SimpleNamespace(numero=1)
        texto = 'Siguiente bloque'
        self.assertEqual(
            aplicar_frase_progreso_al_cerrar_modulo(texto, mod, curso=None),
            texto,
        )


@override_settings(EKI_FRASE_PROGRESO_TURNO=True)
class FraseAlCerrarModuloCopyTests(SimpleTestCase):
    def test_parte_1_de_3_sin_espera(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=1)
        self.assertEqual(
            frase_al_cerrar_modulo(mod, 3, con_espera=False),
            'Parte 1 de 3. Faltan dos y sale el diploma. Puede seguir ahora.',
        )

    def test_parte_2_de_3_sin_espera(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=2)
        self.assertEqual(
            frase_al_cerrar_modulo(mod, 3, con_espera=False),
            'Parte 2 de 3. Falta una y sale el diploma. Puede seguir ahora.',
        )

    def test_con_espera_sin_puede_seguir(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=2)
        self.assertEqual(
            frase_al_cerrar_modulo(mod, 3, con_espera=True),
            'Parte 2 de 3. Falta una y sale el diploma.',
        )

    def test_ultima_parte_vacia(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=3)
        self.assertEqual(frase_al_cerrar_modulo(mod, 3), '')

    def test_faltan_seis_usa_numero(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=1)
        self.assertEqual(
            frase_al_cerrar_modulo(mod, 7, con_espera=False),
            'Parte 1 de 7. Faltan 6 y sale el diploma. Puede seguir ahora.',
        )

    def test_parte_o_total_invalidos(self):
        from core.curso.frase_progreso import frase_al_cerrar_modulo

        mod = SimpleNamespace(numero=0)
        self.assertEqual(frase_al_cerrar_modulo(mod, 3), '')
        self.assertEqual(frase_al_cerrar_modulo(SimpleNamespace(numero=4), 3), '')


@override_settings(EKI_FRASE_PROGRESO_TURNO=True)
class PegarFraseProgresoTests(SimpleTestCase):
    def test_pega_al_inicio_texto_plano(self):
        from core.curso.frase_progreso import pegar_frase_progreso

        frase = 'Parte 1 de 3. Faltan dos y sale el diploma. Puede seguir ahora.'
        self.assertEqual(
            pegar_frase_progreso('Lección', frase),
            frase + '\n\nLección',
        )

    def test_multimsg_en_primera_parte(self):
        from core.curso.frase_progreso import pegar_frase_progreso

        frase = 'Parte 2 de 3. Falta una y sale el diploma. Puede seguir ahora.'
        texto = MULTI_MSG + 'Primera' + SEP + 'Segunda'
        out = pegar_frase_progreso(texto, frase)
        self.assertTrue(out.startswith(MULTI_MSG))
        partes = out[len(MULTI_MSG):].split(SEP)
        self.assertTrue(partes[0].startswith(frase))
        self.assertIn('Primera', partes[0])
        self.assertEqual(partes[1], 'Segunda')

    def test_no_duplica_si_ya_esta(self):
        from core.curso.frase_progreso import pegar_frase_progreso

        frase = 'Parte 1 de 3. Faltan dos y sale el diploma. Puede seguir ahora.'
        ya = frase + '\n\nContenido'
        self.assertIs(pegar_frase_progreso(ya, frase), ya)

    def test_frase_vacia_no_cambia(self):
        from core.curso.frase_progreso import pegar_frase_progreso

        t = 'Solo texto'
        self.assertIs(pegar_frase_progreso(t, ''), t)


@override_settings(EKI_FRASE_PROGRESO_TURNO=True)
class AplicarFraseCierreModuloTests(SimpleTestCase):
    @patch('core.curso.modulo_publicacion.total_modulos_publicados_wa', return_value=3)
    def test_aplica_en_cierre_sin_espera(self, _total):
        from core.curso.frase_progreso import aplicar_frase_progreso_al_cerrar_modulo

        mod = SimpleNamespace(numero=1)
        out = aplicar_frase_progreso_al_cerrar_modulo(
            'Módulo 2 aquí', mod, curso=object(), con_espera=False,
        )
        self.assertTrue(out.startswith('Parte 1 de 3.'))
        self.assertIn('Puede seguir ahora.', out)
        self.assertIn('Módulo 2 aquí', out)

    @patch('core.curso.modulo_publicacion.total_modulos_publicados_wa', return_value=3)
    def test_diploma_path_no_pega_en_ultima_parte(self, _total):
        from core.curso.frase_progreso import aplicar_frase_progreso_al_cerrar_modulo

        mod = SimpleNamespace(numero=3)
        cert = '🎓 Tu certificado'
        self.assertEqual(
            aplicar_frase_progreso_al_cerrar_modulo(cert, mod, curso=object()),
            cert,
        )