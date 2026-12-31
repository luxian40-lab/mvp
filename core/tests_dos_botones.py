"""Piloto «Seguir» / «Tengo una duda» y su línea base, con el arnés de contratos."""
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from core.canal.models_meta_webhook import MetaWebhookEvento
from core.canal.planes_linea import PLAN_CURSO_ASESOR
from core.lineas.principal import dos_botones
from core.management.commands.linea_base_recorrido import medir
from core.models import Cliente, Estudiante, EventOutbox, ProgresoEstudiante, SandboxCanalSesion
from core.tests_support.contrato_linea import (
    LINEA_2,
    LINEA_PRINCIPAL,
    ContratoLineaTestCase,
    Linea,
    crear_curso,
)

TEL = '573001110077'
LINEA_3 = Linea('100000000000003', '573009990003', 'Línea 3')
BOTONES = ['continuemos', 'eki_duda']
ELEGIR = 'core.lineas.principal.dos_botones.elegir_destino'
TUTOR = 'core.agentes.tutor_ia_modulo.generar_respuesta_asistente'


def _textos(envios):
    return '\n'.join(e.texto for e in envios)


@override_settings(EKI_DOS_BOTONES_ENABLED=True, EKI_DOS_BOTONES_ESTUDIANTES='', EKI_DOS_BOTONES_CLIENTES='')
class _Base(ContratoLineaTestCase):
    linea = LINEA_PRINCIPAL

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
        self.org = Cliente.objects.create(
            nombre='Org Piloto', contacto_principal='Coord', email='piloto@eki.test',
            telefono='573000000177', activo=True, fecha_fin_suscripcion=date(2099, 12, 31),
            plan_linea_meta=PLAN_CURSO_ASESOR,
        )
        self.curso = crear_curso('Suelos', modulos=3, cliente=self.org, catalogo=True, orden=1)
        self.est = Estudiante.objects.create(
            cedula='1012345677', nombre='Ana Piloto', telefono=TEL, cliente=self.org, activo=True,
            acepto_terminos=True, estado_chat='ACTIVO', estado_onboarding='completado',
        )
        self.progreso = ProgresoEstudiante.objects.create(
            estudiante=self.est, curso=self.curso, modulo_actual=self.curso.modulos.get(numero=1),
        )
        ajustes = override_settings(EKI_DOS_BOTONES_ESTUDIANTES=str(self.est.pk), **self._extra())
        ajustes.enable()
        self.addCleanup(ajustes.disable)

    def _extra(self):
        return {}

    def di(self, texto):
        return self.escribir(TEL, texto, linea=self.linea)

    def toca(self, boton):
        return self.tocar(TEL, boton, linea=self.linea)

    def sesion(self):
        return SandboxCanalSesion.objects.get(telefono=TEL, phone_id=self.linea.phone_id)

    def modulo(self):
        self.progreso.refresh_from_db()
        return self.progreso.modulo_actual.numero

    def decisiones(self):
        return list(EventOutbox.objects.filter(event_type__startswith='piloto.').order_by('id')
                    .values_list('event_type', flat=True))


class DosBotonesLinea1Tests(_Base):
    def test_apagado_sigue_el_menu(self):
        with override_settings(EKI_DOS_BOTONES_ENABLED=False):
            envios = self.di('hola')
        self.assertEqual(envios[0].ids, ['formacion', 'asesoria'])
        self.assertEqual(self.decisiones(), [])

    def test_fuera_del_piloto_sigue_el_menu(self):
        with override_settings(EKI_DOS_BOTONES_ESTUDIANTES=''):
            envios = self.di('hola')
        self.assertEqual(envios[0].ids, ['formacion', 'asesoria'])

    def test_entra_por_organizacion(self):
        with override_settings(EKI_DOS_BOTONES_ESTUDIANTES='', EKI_DOS_BOTONES_CLIENTES=str(self.org.pk)):
            envios = self.di('hola')
        self.assertEqual(envios[0].ids, BOTONES)

    def test_saludo_muestra_avance_y_dos_botones(self):
        envios = self.di('Hola!')
        self.assertEqual(len(envios), 1)
        self.assertIn('Va en la parte 1 de 3 de *Suelos*', envios[0].texto)
        self.assertEqual(envios[0].botones, ['Seguir', 'Tengo una duda'])
        self.assertEqual(self.decisiones(), ['piloto.inicio'])
        self.assertEqual(EventOutbox.objects.get(event_type='piloto.inicio').payload,
                         {'linea': 'completa', 'curso_id': self.curso.pk})

    def test_avance_con_modulo_cero(self):
        self.curso.modulos.filter(numero=1).update(numero=0)
        self.assertIn('parte 1 de 3', self.di('hola')[0].texto)

    def test_seguir_avanza_el_curso(self):
        self.di('hola')
        envios = self.toca('continuemos')
        self.assertIn('CONTENIDO_Suelos', _textos(envios))
        self.assertIn('piloto.seguir', self.decisiones())

    def test_seguir_escrito_avanza_el_curso(self):
        self.di('hola')
        self.toca('continuemos')
        antes = self.modulo()
        self.di('seguir')
        self.assertEqual(self.modulo(), antes + 1)

    def test_seguir_desde_asesor_con_curso_de_otro_mes(self):
        self.di('hola')
        self.toca('continuemos')
        antes = self.modulo()
        SandboxCanalSesion.objects.filter(telefono=TEL).update(modo='finanzas')
        self.reloj.avanzar(days=40)
        self.toca('continuemos')
        self.assertEqual(self.modulo(), antes + 1)

    @override_settings(EKI_ESTADO_LINEA_ESCRITURA=True, EKI_ESTADO_LINEA_LECTURA=True,
                       EKI_ESTADO_LINEA_SIN_ESPEJO=True)
    def test_seguir_con_la_linea_cerrada_y_otro_curso_abierto(self):
        from core.conversacion.estado_linea import EstadoLinea

        viejo = crear_curso('Riego', cliente=self.org)
        ProgresoEstudiante.objects.create(estudiante=self.est, curso=viejo, completado=True)
        EstadoLinea.objects.create(
            estudiante=self.est, phone_id=self.linea.phone_id, estado_chat='ACTIVO',
            estado_onboarding='curso_finalizado', contexto_temporal={'curso_activo_id': viejo.pk},
        )
        self.assertIn('*Suelos*', self.di('hola')[0].texto)
        self.assertIn('CONTENIDO_Suelos', _textos(self.toca('continuemos')))
        fila = EstadoLinea.objects.get(estudiante=self.est, phone_id=self.linea.phone_id)
        self.assertEqual(fila.contexto_temporal['curso_activo_id'], self.curso.pk)

    def test_duda_de_clase_no_gasta_cupo_ni_avanza(self):
        self.di('hola')
        self.toca('continuemos')
        antes = self.modulo()
        self.assertIn('Cuénteme su duda', _textos(self.toca('eki_duda')))
        with patch(ELEGIR, return_value=('clase', 'llm')), patch(TUTOR, return_value='EXPLICACION'):
            envios = self.di('eso de la materia organica')
        self.assertEqual(envios[0].texto, 'EXPLICACION')
        self.assertEqual(envios[0].ids, BOTONES)
        self.assertEqual(self.sesion().preguntas_mes, 0)
        self.assertEqual(self.modulo(), antes)

    def test_duda_de_asesoria_va_al_especialista_y_gasta_cupo(self):
        self.salida.llm_responde('RESPUESTA_ASESOR')
        self.di('hola')
        self.toca('eki_duda')
        with patch(ELEGIR, return_value=('finanzas', 'llm')):
            envios = self.di('tengo una deuda con el banco')
        self.assertIn('RESPUESTA_ASESOR', _textos(envios))
        self.assertEqual(self.sesion().modo, 'finanzas')
        self.assertEqual(self.sesion().preguntas_mes, 1)
        self.assertIn('piloto.asesor.finanzas', self.decisiones())

    def test_texto_libre_desde_el_menu_va_al_enrutador(self):
        self.salida.llm_responde('clase')
        with patch(TUTOR, return_value='EXPLICACION'):
            envios = self.di('que es el compostaje en frio')
        self.assertEqual(envios[0].texto, 'EXPLICACION')

    def test_sin_claridad_repregunta_una_vez(self):
        self.di('hola')
        self.toca('eki_duda')
        with patch(ELEGIR, return_value=('', 'llm')), patch(TUTOR, return_value='EXPLICACION'):
            self.assertIn('¿Me cuenta un poco más?', _textos(self.di('pues eso de ayer')))
            self.assertEqual(self.di('lo mismo de siempre')[0].texto, 'EXPLICACION')

    def test_tope_diario_de_dudas_de_clase(self):
        with override_settings(EKI_DOS_BOTONES_DUDAS_DIA=1), \
                patch(ELEGIR, return_value=('clase', 'llm')), patch(TUTOR, return_value='EXPLICACION') as tutor:
            self.di('hola')
            self.di('¿qué es el humus?')
            envios = self.di('¿y la lombriz?')
        self.assertEqual(tutor.call_count, 1)
        self.assertIn('Mañana seguimos', _textos(envios))

    def test_menu_sigue_abriendo_el_menu(self):
        self.di('hola')
        self.assertEqual(self.di('menu')[0].ids, ['formacion', 'asesoria'])

    def test_ayuda_va_a_soporte(self):
        with patch(ELEGIR) as elegir:
            envios = self.di('ayuda')
        elegir.assert_not_called()
        self.assertTrue(envios)
        self.assertEqual(self.sesion().modo, 'cursos')
        self.assertEqual(self.decisiones(), [])

    def test_estado_que_espera_respuesta_va_al_curso(self):
        Estudiante.objects.filter(pk=self.est.pk).update(estado_onboarding='esperando_respuesta_modulo')
        with patch(ELEGIR) as elegir, patch('core.views.webhook_meta._procesar_twilio_webhook') as curso:
            from django.http import HttpResponse
            curso.return_value = HttpResponse('OK')
            self.di('creo que la respuesta es la b')
        elegir.assert_not_called()
        curso.assert_called_once()

    def test_correccion_de_datos_no_la_toma_el_piloto(self):
        self.di('hola')
        self.assertIn('Correccion de datos', _textos(self.di('corregir datos')))
        with patch(ELEGIR) as elegir:
            self.di('2')
            self.di('Andes')
        elegir.assert_not_called()
        self.assertEqual(self.decisiones(), ['piloto.inicio'])

    def test_sin_curso_sigue_el_menu(self):
        self.progreso.delete()
        self.assertEqual(self.di('hola')[0].ids, ['formacion', 'asesoria'])

    def test_linea_2_no_cambia(self):
        envios = self.escribir(TEL, 'hola', linea=LINEA_2)
        self.assertFalse([e for e in envios if 'eki_duda' in e.ids])
        self.assertEqual(self.decisiones(), [])

    def test_linea_base_cuenta_y_no_expone_datos(self):
        self.di('hola')
        self.assertEqual(MetaWebhookEvento.objects.get().payload_raw['phone_id'], LINEA_PRINCIPAL.phone_id)
        self.reloj.avanzar(days=1)
        self.di('hola')
        self.reloj.avanzar(days=20)
        r = medir(90, 14)
        fila = r['por_linea']['completa']
        self.assertEqual((fila['personas'], fila['volvieron_d1'], fila['modulo_1']), (1, 1, 0))
        self.assertEqual(r['caida'][('completa', self.curso.pk, 1, 1)], 1)
        self.assertEqual(medir(90, 14, excluir_ids=[self.est.pk])['por_linea'], {})
        salida = StringIO()
        call_command('linea_base_recorrido', stdout=salida)
        self.assertIn('piloto.inicio | 2 | 1', salida.getvalue())
        self.assertNotIn(TEL, salida.getvalue())


@override_settings(
    EKI_LINEA_REGISTRO_PHONE_ID=LINEA_3.phone_id, EKI_LINEA_REGISTRO_E164=LINEA_3.e164,
    EKI_LINEA_REGISTRO_WABA_ID='200000000000003', EKI_LINEA_REGISTRO_FLOW_ID='300000000000003',
    EKI_LINEAS_BD_ENABLED=False, EKI_REGISTRO_VENTANA_BD=False,
)
class DosBotonesLinea3Tests(_Base):
    linea = LINEA_3

    def _extra(self):
        return {'EKI_AGRICAPITAL_CLIENTE_ID': str(self.org.pk)}

    def test_saludo_en_tu_y_seguir_avanza(self):
        envios = self.di('hola')
        self.assertIn('Vas en la parte 1 de 3', envios[0].texto)
        self.assertEqual(envios[0].ids, BOTONES)
        self.assertEqual(envios[0].phone_id, LINEA_3.phone_id)
        self.assertIn('CONTENIDO_Suelos', _textos(self.toca('continuemos')))
        antes = self.modulo()
        self.di('seguir')
        self.assertEqual(self.modulo(), antes + 1)

    def test_duda_y_cursos(self):
        self.assertIn('Cuéntame tu duda', _textos(self.toca('eki_duda')))
        with patch(ELEGIR, return_value=('clase', 'llm')), patch(TUTOR, return_value='EXPLICACION'):
            self.assertEqual(self.di('lo del abono')[0].texto, 'EXPLICACION')
        self.assertIn(f'ver_curso_{self.curso.pk}', self.di('cursos')[0].ids)


class DestinoPorReglasTests(SimpleTestCase):
    def test_ante_la_duda_gana_la_clase(self):
        self.assertEqual(dos_botones.destino_por_reglas('¿cómo manejo la cosecha?', 'Cosecha de café', ['nat']), 'clase')

    def test_tema_ajeno_va_al_asesor(self):
        self.assertEqual(dos_botones.destino_por_reglas('tengo una deuda', 'Suelos', ['finanzas']), 'finanzas')
        self.assertEqual(dos_botones.destino_por_reglas('tengo una deuda', 'Suelos', ['nat']), '')


class AjusteProduccionTests(SimpleTestCase):
    def test_en_produccion_solo_entra_la_ficha_interna(self):
        import importlib
        import os

        from core.tests_production_csrf import _ENV_OK

        with patch.dict(os.environ, {**_ENV_OK, 'EKI_REDIS_FAIL_CLOSED': 'false'}):
            os.environ.pop('EKI_DOS_BOTONES_ENABLED', None)
            os.environ.pop('EKI_DOS_BOTONES_ESTUDIANTES', None)
            mod = importlib.reload(importlib.import_module('mvp_project.settings_production'))
            self.assertTrue(mod.EKI_DOS_BOTONES_ENABLED)
            self.assertEqual(mod.EKI_DOS_BOTONES_ESTUDIANTES, '2478')
            self.assertEqual(mod.EKI_DOS_BOTONES_CLIENTES, '')
            os.environ['EKI_DOS_BOTONES_ENABLED'] = 'false'
            self.assertFalse(importlib.reload(mod).EKI_DOS_BOTONES_ENABLED)
