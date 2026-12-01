"""Inventario de trabados (corte T0): causas, líneas, estabilidad y salida sin teléfonos."""
from datetime import timedelta
from io import StringIO
import json

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.models import (
    Cliente,
    Curso,
    Estudiante,
    ProgresoEstudiante,
    SandboxCanalSesion,
    WhatsappLog,
)
from core.trabados.inventario import CAUSAS, inventario_trabados

LINEA_1 = 'pid_linea_1'
LINEA_2 = 'pid_linea_2'


class TrabadosBase(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nombre='Org T0', activo=True)
        self.curso = Curso.objects.create(
            nombre='Curso T0', descripcion='d', cliente=self.cliente, activo=True,
        )
        self.ahora = timezone.now()
        self._n = 0

    def alumno(self, tel, *, progreso=True, estado='ACTIVO', acepto=True, ctx=None, activo=True):
        self._n += 1
        est = Estudiante.objects.create(
            cedula=f'T0_{self._n}',
            nombre=f'Alumno {self._n}',
            telefono=tel,
            cliente=self.cliente,
            activo=activo,
            estado_chat=estado,
            estado_onboarding='completado',
            acepto_terminos=acepto,
            contexto_temporal=ctx or {},
        )
        if progreso:
            ProgresoEstudiante.objects.create(estudiante=est, curso=self.curso)
        return est

    def log(self, est, *, tipo='SENT', hace=timedelta(minutes=1), mensaje='hola',
            estado='SENT', error='', linea=LINEA_1):
        registro = WhatsappLog.objects.create(
            telefono=est.telefono,
            mensaje=mensaje,
            tipo=tipo,
            estado=estado,
            error_codigo=error,
            phone_id=linea,
            estudiante=est,
        )
        WhatsappLog.objects.filter(pk=registro.pk).update(fecha=self.ahora - hace)
        return registro

    def sano(self, est, linea=LINEA_1):
        """Entrante reciente y saliente normal: no cae en ninguna causa por tiempo."""
        self.log(est, tipo='INCOMING', mensaje='hola', linea=linea)
        self.log(est, tipo='SENT', mensaje='¡Hola! Sigamos.', linea=linea)

    def inventario(self):
        return inventario_trabados(ahora=self.ahora)

    def conteo(self, resultado, causa, linea=LINEA_1):
        return resultado['por_causa'][causa].get(linea, 0)


class CausasTests(TrabadosBase):
    def test_alumno_sano_no_cae_en_ninguna_causa(self):
        self.sano(self.alumno('573100000001'))
        r = self.inventario()
        for causa in CAUSAS:
            self.assertEqual(self.conteo(r, causa), 0, causa)
        self.assertEqual(r['alumnos_sin_causa'], 1)
        self.assertEqual(r['alumnos_con_causa'], 0)

    def test_lock_leccion_viejo_cuenta_y_fresco_no(self):
        viejo = self.alumno('573100000002', ctx={
            '_leccion_enviando': True, '_ts_leccion': self.ahora.timestamp() - 200,
        })
        fresco = self.alumno('573100000003', ctx={
            '_leccion_enviando': True, '_ts_leccion': self.ahora.timestamp() - 5,
        })
        self.sano(viejo)
        self.sano(fresco)
        r = self.inventario()
        self.assertEqual(self.conteo(r, 'lock_leccion'), 1)

    def test_problema_tecnico_si_el_ultimo_saliente_es_ese(self):
        est = self.alumno('573100000004')
        self.log(est, tipo='INCOMING', hace=timedelta(minutes=3))
        self.log(est, tipo='SENT', hace=timedelta(minutes=2), mensaje='Hola')
        self.log(est, tipo='SENT', hace=timedelta(minutes=1),
                 mensaje='⚠️ Tuvimos un problema técnico momentáneo. Vuelve a escribir.')
        self.assertEqual(self.conteo(self.inventario(), 'problema_tecnico'), 1)

    def test_problema_tecnico_superado_por_un_saliente_bueno_no_cuenta(self):
        est = self.alumno('573100000005')
        self.log(est, tipo='INCOMING', hace=timedelta(minutes=3))
        self.log(est, tipo='SENT', hace=timedelta(minutes=2),
                 mensaje='problema técnico momentáneo')
        self.log(est, tipo='SENT', hace=timedelta(minutes=1), mensaje='Seguimos.')
        self.assertEqual(self.conteo(self.inventario(), 'problema_tecnico'), 0)

    def test_error_meta_p0_codigo_exacto(self):
        con = self.alumno('573100000006')
        self.log(con, tipo='INCOMING', hace=timedelta(minutes=3))
        self.log(con, tipo='SENT', hace=timedelta(minutes=1), estado='FAILED', error='131047')
        otro = self.alumno('573100000007')
        self.log(otro, tipo='INCOMING', hace=timedelta(minutes=3))
        self.log(otro, tipo='SENT', hace=timedelta(minutes=1), estado='FAILED', error='132001')
        r = self.inventario()
        self.assertEqual(self.conteo(r, 'error_meta_p0'), 1)

    def test_habeas_sin_aceptar_cuenta_aunque_no_tenga_progreso(self):
        self.alumno('573100000008', progreso=False, estado='ESPERANDO_HABEAS_DATA', acepto=False)
        r = self.inventario()
        self.assertEqual(self.conteo(r, 'habeas', 'sin_linea'), 1)
        self.assertEqual(r['candidatos'], 1)

    def test_pending_viejo_solo_si_pasan_las_horas(self):
        est = self.alumno('573100000009')
        self.log(est, tipo='INCOMING', hace=timedelta(minutes=5))
        self.log(est, tipo='SENT', hace=timedelta(hours=3), estado='PENDING', mensaje='x')
        otro = self.alumno('573100000010')
        self.log(otro, tipo='INCOMING', hace=timedelta(minutes=5))
        self.log(otro, tipo='SENT', hace=timedelta(minutes=10), estado='PENDING', mensaje='y')
        self.assertEqual(self.conteo(self.inventario(), 'pending_viejo'), 1)

    def test_ventana_sin_entrante_reciente(self):
        viejo = self.alumno('573100000011')
        self.log(viejo, tipo='INCOMING', hace=timedelta(hours=25))
        self.log(viejo, tipo='SENT', hace=timedelta(hours=24), mensaje='Hola')
        reciente = self.alumno('573100000012')
        self.sano(reciente)
        self.assertEqual(self.conteo(self.inventario(), 'ventana_sin_retoma'), 1)

    def test_asesoria_con_progreso_abierto(self):
        est = self.alumno('573100000013')
        self.sano(est)
        SandboxCanalSesion.objects.create(telefono='573100000013', modo='asesoria')
        self.assertEqual(self.conteo(self.inventario(), 'asesoria_sin_retorno'), 1)

    def test_inactivo_con_progreso_no_entra(self):
        inactivo = self.alumno('573100000014', activo=False)
        self.log(inactivo, tipo='INCOMING', hace=timedelta(hours=40))
        self.log(inactivo, tipo='SENT', hace=timedelta(hours=39), estado='PENDING')
        r = self.inventario()
        self.assertEqual(r['candidatos'], 0)
        for causa in CAUSAS:
            self.assertEqual(r['por_causa'][causa], {}, causa)


class LineasTests(TrabadosBase):
    def test_cuenta_por_linea_de_su_ultimo_log(self):
        uno = self.alumno('573100000020')
        self.sano(uno, linea=LINEA_1)
        dos = self.alumno('573100000021')
        self.log(dos, tipo='INCOMING', hace=timedelta(hours=30), linea=LINEA_2)
        r = self.inventario()
        self.assertEqual(r['total_por_linea'].get(LINEA_1), 1)
        self.assertEqual(r['total_por_linea'].get(LINEA_2), 1)
        self.assertEqual(self.conteo(r, 'ventana_sin_retoma', LINEA_2), 1)
        self.assertEqual(self.conteo(r, 'ventana_sin_retoma', LINEA_1), 0)

    def test_sin_logs_con_linea_queda_en_sin_linea(self):
        self.alumno('573100000022')
        r = self.inventario()
        self.assertEqual(r['total_por_linea'].get('sin_linea'), 1)


class EstabilidadYSalidaTests(TrabadosBase):
    def test_dos_corridas_dan_el_mismo_conteo(self):
        self.sano(self.alumno('573100000030'))
        bad = self.alumno('573100000031')
        self.log(bad, tipo='INCOMING', hace=timedelta(hours=30))
        self.assertEqual(self.inventario(), self.inventario())

    def test_filtro_por_cliente(self):
        self.alumno('573100000032')
        otro_cliente = Cliente.objects.create(nombre='Otra org', activo=True)
        ajeno = Estudiante.objects.create(
            cedula='T0_AJENO', nombre='Ajeno', telefono='573100000033', cliente=otro_cliente,
            activo=True, estado_chat='ACTIVO', acepto_terminos=True,
        )
        ProgresoEstudiante.objects.create(estudiante=ajeno, curso=self.curso)
        r = inventario_trabados(ahora=self.ahora, cliente_id=self.cliente.id)
        self.assertEqual(r['candidatos'], 1)

    def test_comando_json_no_imprime_telefonos_ni_ids(self):
        est = self.alumno('573100000040')
        self.log(est, tipo='INCOMING', hace=timedelta(hours=30))
        out = StringIO()
        call_command('inventario_trabados', '--json', stdout=out)
        texto = out.getvalue()
        self.assertNotIn('573100000040', texto)
        datos = json.loads(texto)
        self.assertEqual(datos['candidatos'], 1)
        self.assertEqual(set(datos['por_causa']), set(CAUSAS))
        # Estructura cerrada: ninguna clave nueva puede colar un id o un teléfono.
        self.assertEqual(
            set(datos),
            {
                'ahora', 'cliente_id', 'candidatos', 'total_por_linea', 'por_causa',
                'sin_causa_por_linea', 'alumnos_con_causa', 'alumnos_sin_causa',
            },
        )

    def test_comando_tabla_no_imprime_telefonos(self):
        est = self.alumno('573100000041')
        self.log(est, tipo='INCOMING', hace=timedelta(hours=30))
        out = StringIO()
        call_command('inventario_trabados', stdout=out)
        self.assertNotIn('573100000041', out.getvalue())
        self.assertIn('ventana_sin_retoma', out.getvalue())
