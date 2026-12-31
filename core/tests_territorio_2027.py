"""Territorio 2027: texto libre, k por persona y señales de los cinco asesores."""
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from core.agentes.event_engine import correlacionar_clusters, publicar_evento, registrar_senal_territorial
from core.analitica.agregado_territorial import agregar_hechos_territorio
from core.analitica.alerta_territorial_ops import build_territorio_alertas_snapshot
from core.analitica.personas_territorio import actor_de
from core.analitica.senal_oficio import anotar_oficio_si_toca
from core.analitica.senal_shadow import procesar_senal_shadow_nat
from core.canal.sandbox_canal import salida_por_phone_id
from core.models import AlertaTerritorial, Estudiante, EstudianteEventoAprendizaje, EventOutbox, SenalTerritorial
from core.territorio.divipola import resolver_territory_id
from portal.geo_catalogo import _divipola_por_clave, resolver_ubicacion
from portal.geo_texto_libre import ALIAS_MUNICIPIO

PHONE_L1 = '100000000000001'
PHONE_L2 = '100000000000002'
PHONE_L3 = '1477762615411333'

AJUSTES = dict(
    EKI_LINEAS_BD_ENABLED=False,
    META_LINEAS='',
    SANDBOX_WHATSAPP_PHONE_ID=PHONE_L1,
    WHATSAPP_PHONE_ID=PHONE_L1,
    BOT_COMERCIAL_SANDBOX_NUMBER='573011859158',
    WHATSAPP_PHONE_NUMBER_ID_2=PHONE_L2,
    WHATSAPP_NUMERO_2_E164='573009536193',
    EKI_LINEA_REGISTRO_PHONE_ID=PHONE_L3,
    EKI_LINEA_REGISTRO_E164='573019018929',
    EKI_LINEA_REGISTRO_WABA_ID='1560693046090506',
)


class TextoLibreTests(SimpleTestCase):
    def test_reconoce_formas_reales(self):
        casos = [
            ('La Plata Huila', '', 'LA PLATA|HUILA'),
            ('Suaza Huila..', '', 'SUAZA|HUILA'),
            ('Manati, Atlantico', '', 'MANATI|ATLANTICO'),
            ('Ocana Norte De Santander', '', 'OCANA|NORTE DE SANTANDER'),
            ('Cimitarrasantander', '', 'CIMITARRA|SANTANDER'),
            ('Mariquita Tolima', '', 'SAN SEBASTIAN DE MARIQUITA|TOLIMA'),
            ('El Carmen De Chicuri Santander', '', 'EL CARMEN DE CHUCURI|SANTANDER'),
            ('Sanjose Del Guaviare Vereda Centro', '', 'SAN JOSE DEL GUAVIARE|GUAVIARE'),
            ('Bogotá D.C', 'Bogota D.C', 'BOGOTA, D.C.|BOGOTA, D.C.'),
            ('meta', 'puerto gaitan', 'PUERTO GAITAN|META'),
            ('Cartagena', 'Bolivar', 'CARTAGENA DE INDIAS|BOLIVAR'),
            ('Villeta', 'cundimanarca', 'VILLETA|CUNDINAMARCA'),
            ('puerto wilches, puente sogamoso', 'Santander', 'PUERTO WILCHES|SANTANDER'),
        ]
        for mun, dep, clave in casos:
            with self.subTest(mun=mun):
                self.assertEqual(resolver_ubicacion(mun, dep).clave_municipio, clave)

    def test_no_inventa(self):
        for mun, dep in [
            ('Norte de santander', ''), ('Sabanalarga', ''), ('Guadalupe', ''),
            ('no se', ''), ('vereda la esperanza', ''), ('PuebloQueNoExisteXYZ', 'Antioquia'),
        ]:
            with self.subTest(mun=mun):
                self.assertEqual(resolver_territory_id(mun, dep), '')

    def test_alias_existen_en_catalogo(self):
        for claves in ALIAS_MUNICIPIO.values():
            for clave in claves:
                self.assertIn(clave, _divipola_por_clave())

    def test_modo_estricto_no_cambia(self):
        self.assertNotEqual(
            resolver_ubicacion('La Plata Huila', '', permitir_aproximado=False).nivel, 'municipio',
        )


def _eventos(tipo, personas, *, veces=1, tid='05001', desde=1):
    for p in range(desde, desde + personas):
        for _ in range(veces):
            publicar_evento(event_type=tipo, territory_id=tid, actor_tipo='estudiante', actor_id=p)


@override_settings(
    EKI_TERRITORIO_K_PERSONAS=True, EKI_IQ_RURAL_K=10, DATA_LAKE_ENABLED=False,
    ALERTA_TERRITORIAL_MIN_K=3, ALERTA_TERRITORIAL_VENTANA_HORAS=72,
    SENAL_CLASIFICADOR_ENABLED=True, SENAL_PERSISTIR_SENALES=True,
)
class KPorPersonaTests(TestCase):
    def test_muchos_eventos_de_una_persona_no_alcanzan(self):
        _eventos('aprendizaje.listo_recibido', 1, veces=12)
        for _ in range(12):
            publicar_evento(event_type='alerta.agro.plaga.cluster.roya', territory_id='05001')
        out = agregar_hechos_territorio('05001', ventana_horas=72)
        self.assertEqual(out['estado'], 'cobertura_insuficiente')

    def test_eventos_de_aprendizaje_llenan_dimensiones(self):
        _eventos('aprendizaje.modulo_completado', 10, veces=2)
        _eventos('aprendizaje.recordatorio_respondido', 10)
        _eventos('aprendizaje.media_entregada', 2)
        out = agregar_hechos_territorio('05001', ventana_horas=72)
        self.assertEqual(out['estado'], 'ok')
        self.assertEqual(out['n'], 10)
        dims = out['dimensiones_v0']
        self.assertEqual(dims['actividad_formativa'], 10)
        self.assertEqual(dims['retencion'], 10)
        self.assertIsNone(dims['salud_entrega'])
        self.assertEqual(dims['densidad_senales'], 0)

    def test_alerta_pide_personas_distintas(self):
        for _ in range(4):
            registrar_senal_territorial(tipo='agro.plaga.roya', territory_id='05001', actor_id=1)
        for _ in range(4):
            registrar_senal_territorial(tipo='agro.plaga.roya', territory_id='05001')
        self.assertFalse(AlertaTerritorial.objects.exists())
        for p in (2, 3):
            registrar_senal_territorial(tipo='agro.plaga.roya', territory_id='05001', actor_id=p)
        alerta = AlertaTerritorial.objects.get()
        self.assertEqual(alerta.conteo, 3)
        self.assertIn('personas', alerta.explicacion)

    def test_uso_de_asesor_no_abre_alerta(self):
        for p in range(1, 5):
            SenalTerritorial.objects.create(
                tipo='oficio.coach', territory_id='05001', occurred_at=timezone.now(),
                metadata={'actor': actor_de(p)},
            )
        self.assertEqual(correlacionar_clusters(), [])
        fila = build_territorio_alertas_snapshot()['filas'][0]
        self.assertEqual(fila['n'], 4)
        self.assertFalse(fila['sobre_umbral'])

    def test_sombra_una_vez_al_dia_y_sin_texto(self):
        est = Estudiante.objects.create(cedula='t27', nombre='Ana', telefono='573009990401', territory_id='05001')
        texto = 'tengo roya en mi lote secreto'
        senal = procesar_senal_shadow_nat(texto=texto, estudiante=est)
        self.assertEqual(senal.metadata['actor'], actor_de(est.pk))
        self.assertNotIn('secreto', str(senal.metadata))
        self.assertIsNone(procesar_senal_shadow_nat(texto=texto, estudiante=est))


@override_settings(
    **AJUSTES, EKI_HECHO_OFICIO_ENABLED=True, EKI_SENALES_ASESORES=True,
    EKI_TERRITORIO_K_PERSONAS=True, DATA_LAKE_ENABLED=False,
    SENAL_CLASIFICADOR_ENABLED=True, SENAL_PERSISTIR_SENALES=True,
)
class SenalesAsesoresTests(TestCase):
    tel = '573009990402'

    def setUp(self):
        self.est = Estudiante.objects.create(
            cedula='t28', nombre='Ana', telefono=self.tel, municipio='La Plata Huila',
        )

    def test_los_cinco_oficios_dejan_senal(self):
        with salida_por_phone_id(PHONE_L1):
            for oficio in ('coach', 'nat', 'ventas', 'finanzas', 'ia_campo'):
                self.assertTrue(anotar_oficio_si_toca(telefono=self.tel, oficio=oficio))
        self.assertEqual(SenalTerritorial.objects.count(), 5)
        self.assertEqual(
            set(EventOutbox.objects.values_list('actor_pseudo', flat=True)), {actor_de(self.est.pk)},
        )

    def test_dos_personas_seguidas_cuentan_las_dos(self):
        Estudiante.objects.create(cedula='t29', nombre='Bo', telefono='573009990403', municipio='La Plata Huila')
        with salida_por_phone_id(PHONE_L1):
            self.assertTrue(anotar_oficio_si_toca(telefono=self.tel, oficio='ventas'))
            self.assertTrue(anotar_oficio_si_toca(telefono='573009990403', oficio='ventas'))

    def test_clasifica_solo_la_familia_del_oficio(self):
        with salida_por_phone_id(PHONE_L1):
            anotar_oficio_si_toca(telefono=self.tel, oficio='coach', texto='no consigo trabajo')
            anotar_oficio_si_toca(telefono=self.tel, oficio='ia_campo', texto='tengo roya')
        tipos = set(SenalTerritorial.objects.filter(fuente='shadow_rules_v0').values_list('tipo', flat=True))
        self.assertEqual(tipos, {'empleo.barrera.general'})

    def test_linea_2_sigue_fuera(self):
        with salida_por_phone_id(PHONE_L2):
            self.assertFalse(anotar_oficio_si_toca(telefono=self.tel, oficio='ventas'))

    def _hook_nat(self):
        from core.bot_comercial.salida import _senal_shadow

        _senal_shadow(
            es_saludo=False, msg_normalizado='tengo roya', msg_body='tengo roya',
            telefono_limpio=self.tel, cliente_nati=None, ctx_agro=None,
        )

    def test_hook_de_nat_vuelve_a_correr(self):
        self._hook_nat()
        self.assertTrue(SenalTerritorial.objects.filter(tipo='agro.plaga.roya').exists())

    @override_settings(EKI_SENALES_ASESORES=False)
    def test_hook_de_nat_apagado(self):
        self._hook_nat()
        self.assertFalse(SenalTerritorial.objects.exists())


class CoberturaTests(TestCase):
    def test_reporte_por_organizacion(self):
        for i, mun in enumerate(('La Plata Huila', 'Norte de santander', '')):
            est = Estudiante.objects.create(
                cedula=f'c{i}', nombre='Ana', telefono=f'57300999050{i}', municipio=mun,
            )
            EstudianteEventoAprendizaje.objects.create(estudiante=est, tipo='listo_recibido')
        out = StringIO()
        call_command('cobertura_territorial', stdout=out)
        self.assertIn('- | 3 | 1 | 1 | 1', out.getvalue())

    def test_avisa_sal_por_defecto(self):
        for sal, avisa in (('eki-lake-v0', True), ('otra-sal-de-prueba', False)):
            out = StringIO()
            with override_settings(DATA_LAKE_PSEUDO_SALT=sal):
                call_command('cobertura_territorial', stdout=out)
            self.assertEqual('DATA_LAKE_PSEUDO_SALT' in out.getvalue(), avisa)
