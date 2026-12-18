"""Botón Continuar en el último paso, con la frase de parte encendida.

El puntero ya está en el último paso activo (paso == n), sin evaluación
pendiente. El id del botón es «continuemos». Ese mensaje entrega la clase,
cierra la parte y lleva la frase delante.
"""
import time

from django.test import TestCase, override_settings

from core.conversacion.avance_whatsapp import MARCADOR_BOTON_CONTINUEMOS
from core.conversacion.response_templates import get_response_for_intent
from core.models import (
    Curso,
    Estudiante,
    Modulo,
    ModuloCompletado,
    PasoModulo,
    ProgresoEstudiante,
    SeccionModulo,
)

_FRASE = 'Parte 1 de 2. Falta una y sale el diploma. Puede seguir ahora.'


def _soltar_candado(estudiante):
    est = Estudiante.objects.get(pk=estudiante.id)
    ctx = dict(est.contexto_temporal or {})
    ctx['_ts_leccion'] = time.time() - 120
    ctx.pop('_leccion_enviando', None)
    est.contexto_temporal = ctx
    est.save(update_fields=['contexto_temporal'])


@override_settings(EKI_FRASE_PROGRESO_TURNO=True)
class ContinuarEnUltimoPasoTests(TestCase):
    """Dos partes publicadas. La primera tiene dos secciones y el estudiante ya va en la última."""

    def setUp(self):
        self.curso = Curso.objects.create(
            nombre='Curso ultimo paso',
            descripcion='d',
            dias_espera_entre_modulos=0,
            usar_agentes_ia=False,
        )
        self.m1 = Modulo.objects.create(
            curso=self.curso,
            numero=1,
            titulo='Parte uno',
            descripcion='d',
            contenido='legacy uno',
            duracion_dias=7,
            modo_entrega=Modulo.MODO_ENTREGA_PASOS,
            publicado_wa=True,
        )
        self.m2 = Modulo.objects.create(
            curso=self.curso,
            numero=2,
            titulo='Parte dos',
            descripcion='d',
            contenido='legacy dos',
            duracion_dias=7,
            modo_entrega=Modulo.MODO_ENTREGA_PASOS,
            publicado_wa=True,
        )
        s1 = SeccionModulo.objects.create(modulo=self.m1, orden=1, titulo='')
        s1b = SeccionModulo.objects.create(modulo=self.m1, orden=2, titulo='')
        PasoModulo.objects.create(
            modulo=self.m1,
            seccion=s1,
            orden=1,
            titulo='Paso ya visto',
            tipo=PasoModulo.TIPO_CONTENIDO,
            contenido='CLASE_YA_ENTREGADA',
            activo=True,
        )
        PasoModulo.objects.create(
            modulo=self.m1,
            seccion=s1b,
            orden=2,
            titulo='Ultimo paso',
            tipo=PasoModulo.TIPO_CONTENIDO,
            contenido='CLASE_ULTIMO_PASO',
            activo=True,
        )
        s2 = SeccionModulo.objects.create(modulo=self.m2, orden=1, titulo='')
        PasoModulo.objects.create(
            modulo=self.m2,
            seccion=s2,
            orden=1,
            titulo='Arranque parte dos',
            tipo=PasoModulo.TIPO_CONTENIDO,
            contenido='CLASE_PARTE_DOS',
            activo=True,
        )
        self.est = Estudiante.objects.create(
            cedula='88001122',
            nombre='Ultimo Paso',
            telefono='573009988001',
            acepto_terminos=True,
            estado_chat='ACTIVO',
        )
        self.prog = ProgresoEstudiante.objects.create(
            estudiante=self.est,
            curso=self.curso,
            modulo_actual=self.m1,
            paso_actual_modulo=2,
            esperando_respuesta_evaluacion_paso=False,
        )

    def _continuar(self):
        _soltar_candado(self.est)
        return get_response_for_intent(
            'continuar_leccion',
            self.est.nombre,
            estudiante_id=self.est.id,
            mensaje_original='continuemos',
            _bypass_anti_duplicado=True,
        )

    def test_boton_en_el_ultimo_paso_entrega_la_clase_y_la_frase(self):
        r1 = self._continuar()
        self.assertIn('CLASE_ULTIMO_PASO', r1)
        self.assertNotIn('CLASE_YA_ENTREGADA', r1)
        self.assertNotIn('CLASE_PARTE_DOS', r1)
        self.assertIn(_FRASE, r1)
        self.assertIn(MARCADOR_BOTON_CONTINUEMOS, r1)
        self.assertNotIn('listo', r1.lower())
        self.assertTrue(r1.startswith('[MULTI_MSG]' + _FRASE))

        self.prog.refresh_from_db()
        self.assertTrue(
            ModuloCompletado.objects.filter(progreso=self.prog, modulo=self.m1).exists()
        )
        self.assertEqual(self.prog.modulo_actual_id, self.m2.id)
        self.assertEqual(self.prog.paso_actual_modulo, 1)

    def test_siguiente_boton_abre_la_otra_parte_sin_repetir_la_frase(self):
        self._continuar()
        r2 = self._continuar()
        self.assertIn('CLASE_PARTE_DOS', r2)
        self.assertNotIn('Parte 1 de 2', r2)
        self.assertIn(MARCADOR_BOTON_CONTINUEMOS, r2)

    def test_boton_a_mitad_de_parte_no_pone_la_frase(self):
        self.prog.paso_actual_modulo = 1
        self.prog.save(update_fields=['paso_actual_modulo'])
        r = self._continuar()
        self.assertIn('CLASE_YA_ENTREGADA', r)
        self.assertNotIn('CLASE_ULTIMO_PASO', r)
        self.assertNotIn('Parte 1 de 2', r)
        self.assertIn(MARCADOR_BOTON_CONTINUEMOS, r)
        self.prog.refresh_from_db()
        self.assertFalse(
            ModuloCompletado.objects.filter(progreso=self.prog, modulo=self.m1).exists()
        )
        self.assertEqual(self.prog.paso_actual_modulo, 2)

    @override_settings(EKI_FRASE_PROGRESO_TURNO=False)
    def test_con_flag_apagado_el_boton_no_pone_la_frase(self):
        r1 = self._continuar()
        self.assertIn('CLASE_ULTIMO_PASO', r1)
        self.assertNotIn('Parte 1 de 2', r1)
        self.assertIn(MARCADOR_BOTON_CONTINUEMOS, r1)


@override_settings(EKI_FRASE_PROGRESO_TURNO=True)
class ContinuarCierraYAbreCompaneroTests(TestCase):
    """Prod 16-dic 0629: la frase salía otra vez en «Soy el Compañero»."""

    def setUp(self):
        self.curso = Curso.objects.create(
            nombre='Curso con checkpoint',
            descripcion='d',
            dias_espera_entre_modulos=0,
            usar_agentes_ia=True,
            nombre_agente_asistente='Compañero',
            nombre_agente_tutor='Formador',
        )
        self.m1 = Modulo.objects.create(
            curso=self.curso,
            numero=1,
            titulo='Parte uno',
            descripcion='d',
            contenido='legacy uno',
            duracion_dias=7,
            modo_entrega=Modulo.MODO_ENTREGA_PASOS,
            publicado_wa=True,
            facilitador_checkpoint=Modulo.FACILITADOR_CP_SI,
        )
        self.m2 = Modulo.objects.create(
            curso=self.curso,
            numero=2,
            titulo='Parte dos',
            descripcion='d',
            contenido='legacy dos',
            duracion_dias=7,
            modo_entrega=Modulo.MODO_ENTREGA_PASOS,
            publicado_wa=True,
        )
        s1 = SeccionModulo.objects.create(modulo=self.m1, orden=1, titulo='')
        PasoModulo.objects.create(
            modulo=self.m1,
            seccion=s1,
            orden=1,
            titulo='Unico paso',
            tipo=PasoModulo.TIPO_CONTENIDO,
            contenido='CLASE_UNICO',
            activo=True,
        )
        s2 = SeccionModulo.objects.create(modulo=self.m2, orden=1, titulo='')
        PasoModulo.objects.create(
            modulo=self.m2,
            seccion=s2,
            orden=1,
            titulo='Arranque parte dos',
            tipo=PasoModulo.TIPO_CONTENIDO,
            contenido='CLASE_PARTE_DOS',
            activo=True,
        )
        self.est = Estudiante.objects.create(
            cedula='88001123',
            nombre='Con Companero',
            telefono='573009988002',
            acepto_terminos=True,
            estado_chat='ACTIVO',
            estado_onboarding='completado',
        )
        self.prog = ProgresoEstudiante.objects.create(
            estudiante=self.est,
            curso=self.curso,
            modulo_actual=self.m1,
            paso_actual_modulo=1,
            esperando_respuesta_evaluacion_paso=False,
        )

    def _continuar(self):
        _soltar_candado(self.est)
        return get_response_for_intent(
            'continuar_leccion',
            self.est.nombre,
            estudiante_id=self.est.id,
            mensaje_original='continuemos',
            _bypass_anti_duplicado=True,
        )

    def test_el_companero_no_repite_la_frase(self):
        r1 = self._continuar()
        self.assertIn(_FRASE, r1)
        r2 = self._continuar()
        self.assertIn('Compañero', r2)
        self.assertNotIn('sale el diploma', r2)
        self.assertEqual(r2.count('Parte 1 de 2'), 0)
