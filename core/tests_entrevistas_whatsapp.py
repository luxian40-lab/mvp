"""WhatsApp: eki Entrevistas en la lista de agentes, solo para el número de prueba."""
from datetime import date

from django.core.cache import cache
from django.test import TestCase, override_settings

from core.canal.planes_linea import PLAN_CURSO_ASESOR
from core.curso.inscripcion_curso import inscribir_estudiante_en_curso
from core.lineas.oferta import filas_agentes
from core.models import Cliente, Estudiante, SandboxCanalSesion
from core.tests_support.contrato_linea import (
    LINEA_2,
    LINEA_PRINCIPAL,
    ContratoLineaTestCase,
    crear_curso,
    mensaje_boton_plantilla,
)

TEL_QA = '573026480629'
TEL_OTRO = '573001110001'
CEDULA_QA = '1098765401'
CEDULA_OTRO = '1012345678'
CINCO = ['Agrónomo', 'Coach', 'Innovación e IA', 'Ventas', 'Finanzas']
SOLO_CURSO = 'Esta línea es solo del curso'


class VisibilidadEntrevistasTests(TestCase):
    def test_otro_telefono_sigue_con_los_cinco(self):
        ids = [fila[0] for fila in filas_agentes(TEL_OTRO)]
        self.assertEqual(ids, ['nat', 'coach', 'profe', 'ventas', 'finanzas'])

    def test_el_numero_de_prueba_ve_entrevistas_con_el_flag_apagado(self):
        ids = [fila[0] for fila in filas_agentes(TEL_QA)]
        self.assertEqual(ids, ['nat', 'coach', 'profe', 'ventas', 'finanzas', 'entrevistas'])

    @override_settings(EKI_ENTREVISTAS_ENABLED=True)
    def test_con_el_flag_prendido_cualquier_telefono_ve_entrevistas(self):
        ids = [fila[0] for fila in filas_agentes(TEL_OTRO)]
        self.assertEqual(ids[-1], 'entrevistas')


class ContratoEntrevistasWhatsAppTests(ContratoLineaTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.org = Cliente.objects.create(
            nombre='Org Entrevistas',
            contacto_principal='Coord',
            email='entrevistas@eki.test',
            telefono='573000000333',
            activo=True,
            fecha_fin_suscripcion=date(2099, 12, 31),
            plan_linea_meta=PLAN_CURSO_ASESOR,
        )
        self.curso = crear_curso('GeneralEnt', catalogo=True, orden=1)
        self.qa = Estudiante.objects.create(
            cedula=CEDULA_QA, nombre='Julian QA', telefono=TEL_QA, cliente=self.org, activo=True,
        )
        self.otro = Estudiante.objects.create(
            cedula=CEDULA_OTRO, nombre='Ana Contrato', telefono=TEL_OTRO, cliente=self.org, activo=True,
        )

    def _hasta_menu(self, tel, cedula, est):
        self.lanzar_campana([est])
        self.turno(tel, mensaje_boton_plantilla('Iniciar'))
        self.escribir(tel, 'acepto')
        self.escribir(tel, cedula)
        return self.tocar(tel, 'si', 'Sí')

    def test_asesoria_del_otro_telefono_sigue_con_cinco_agentes(self):
        self._hasta_menu(TEL_OTRO, CEDULA_OTRO, self.otro)
        envios = self.tocar(TEL_OTRO, 'asesoria', 'Asesoría')
        self.assertEqual(envios[0].botones, CINCO)

    def test_el_numero_de_prueba_ve_entrevistas_en_la_lista(self):
        self._hasta_menu(TEL_QA, CEDULA_QA, self.qa)
        envios = self.tocar(TEL_QA, 'asesoria', 'Asesoría')
        self.assertEqual(envios[0].botones, CINCO + ['Entrevistas'])
        self.assertIn('entrevistas', envios[0].ids)

    def test_tocar_entrevistas_pide_el_trabajo_y_sigue_el_turno(self):
        self._hasta_menu(TEL_QA, CEDULA_QA, self.qa)
        self.tocar(TEL_QA, 'asesoria', 'Asesoría')
        inicio = self.elegir(TEL_QA, 'entrevistas', 'Entrevistas')
        self.assertIn('¿Qué trabajo estás buscando?', inicio[0].texto)
        siguiente = self.escribir(TEL_QA, 'vendedor en una tienda')
        self.assertIn('¿Has trabajado antes?', siguiente[0].texto)
        sesion = SandboxCanalSesion.objects.get(telefono=TEL_QA, phone_id=LINEA_PRINCIPAL.phone_id)
        self.assertEqual(sesion.modo, 'entrevistas')
        self.assertEqual(sesion.preguntas_mes, 0)

    def test_otro_telefono_que_escribe_entrevistas_no_entra(self):
        self._hasta_menu(TEL_OTRO, CEDULA_OTRO, self.otro)
        self.tocar(TEL_OTRO, 'asesoria', 'Asesoría')
        envios = self.escribir(TEL_OTRO, 'entrevistas')
        textos = ' '.join(e.texto for e in envios)
        self.assertNotIn('¿Qué trabajo estás buscando?', textos)
        self.assertEqual(envios[0].botones, CINCO)


class Linea2EntrevistasTests(ContratoLineaTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.org = Cliente.objects.create(
            nombre='Org Lineal QA',
            contacto_principal='Coord',
            email='linealqa@eki.test',
            telefono='573000000444',
            activo=True,
            fecha_fin_suscripcion=date(2099, 12, 31),
        )
        self.curso = crear_curso('LinealQA', cliente=self.org, orden=1)
        self.qa = Estudiante.objects.create(
            cedula=CEDULA_QA, nombre='Julian QA', telefono=TEL_QA, cliente=self.org, activo=True,
        )
        inscribir_estudiante_en_curso(self.qa, self.curso)

    def test_con_curso_abierto_la_linea_2_sigue_solo_del_curso(self):
        self.lanzar_campana([self.qa], linea=LINEA_2, nombre='inicio')
        self.turno(TEL_QA, mensaje_boton_plantilla('Iniciar'), linea=LINEA_2)
        self.escribir(TEL_QA, 'acepto', linea=LINEA_2)
        self.escribir(TEL_QA, CEDULA_QA, linea=LINEA_2)
        self.escribir(TEL_QA, 'si', linea=LINEA_2)
        envios = self.escribir(TEL_QA, 'entrevistas', linea=LINEA_2)
        self.assertEqual(len(envios), 1)
        self.assertIn(SOLO_CURSO, envios[0].texto)
        self.assertNotIn('¿Qué trabajo estás buscando?', envios[0].texto)
