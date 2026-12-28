"""Cifras de Uso de plataforma: cursos del cliente, generales y sin inventar tasas."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core.models import Cliente, Curso, Estudiante, ProgresoEstudiante, WhatsappLog
from core.certificados.models_certificados import Certificado
from portal.dashboard_ops import resumen_dashboard_rapido
from portal.models import PortalUsuario
from portal.uso_plataforma import _serie_desde_primer_dato, uso_plataforma


@override_settings(SECURE_SSL_REDIRECT=False)
class UsoPlataformaTests(TestCase):
    def setUp(self):
        self.org = Cliente.objects.create(
            nombre='Amalthea',
            contacto_principal='A',
            email='uso@test.com',
            telefono='573009990000',
            activo=True,
            portal_productos='cursos',
        )
        self.propio = Curso.objects.create(nombre='Curso finca', cliente=self.org, activo=True)
        self.general = Curso.objects.create(
            nombre='Tome las riendas de su dinero',
            cliente=None,
            catalogo_menu=True,
            activo=True,
        )
        ahora = timezone.now()
        self.ana = self._est('Ana', '573001110001')
        self.beto = self._est('Beto', '573001110002')
        self.caro = self._est('Caro', '573001110003')
        self.dani = self._est('Dani', '573001110004')
        self.eva = self._est('Eva', '573001110005')
        ProgresoEstudiante.objects.create(
            estudiante=self.ana, curso=self.propio, completado=False,
            fecha_ultimo_avance=ahora,
        )
        ProgresoEstudiante.objects.create(
            estudiante=self.beto, curso=self.general, completado=False,
            fecha_ultimo_avance=ahora - timedelta(days=40),
        )
        ProgresoEstudiante.objects.create(
            estudiante=self.caro, curso=self.propio, completado=True,
            fecha_ultimo_avance=ahora,
        )
        ProgresoEstudiante.objects.create(
            estudiante=self.eva, curso=self.propio, completado=False,
            fecha_ultimo_avance=ahora - timedelta(days=40),
        )
        Certificado.objects.create(
            estudiante=self.caro,
            curso=self.propio,
            calificacion_final=Decimal('90.00'),
            fecha_inicio=timezone.localdate(),
            emitido=True,
        )
        reciente = WhatsappLog.objects.create(
            telefono=self.eva.telefono, mensaje='sigo', tipo='INCOMING', estudiante=self.eva,
        )
        WhatsappLog.objects.filter(pk=reciente.pk).update(fecha=ahora)

    def _est(self, nombre, telefono):
        return Estudiante.objects.create(
            nombre=nombre,
            cedula=telefono[-6:],
            telefono=telefono,
            cliente=self.org,
            activo=True,
        )

    def test_en_curso_no_cuenta_solo_aceptar_flujo(self):
        """Progreso abierto sin avance real no entra en En curso."""
        solo_acepto = self._est('Solo', '573001110006')
        ProgresoEstudiante.objects.create(
            estudiante=solo_acepto, curso=self.propio, completado=False,
            fecha_ultimo_avance=None,
        )
        data = uso_plataforma(self.org)
        self.assertEqual(data['registrados'], 6)
        self.assertEqual(data['en_curso'], 3)

    def test_no_cuenta_telefono_prueba_ni_fuera_de_flow(self):
        """Hook 0629 y quien no viene de flow_registro no entran si ya hay cohorte flow."""
        for est in (self.ana, self.beto, self.caro, self.dani, self.eva):
            est.wa_optin_origen = 'flow_registro'
            est.save(update_fields=['wa_optin_origen'])
        hook = self._est('Julian', '573026480629')
        hook.wa_optin_origen = 'habeas'
        hook.save(update_fields=['wa_optin_origen'])
        ProgresoEstudiante.objects.create(
            estudiante=hook, curso=self.propio, completado=True,
            fecha_ultimo_avance=timezone.now(),
        )
        Certificado.objects.create(
            estudiante=hook,
            curso=self.propio,
            calificacion_final=Decimal('95.00'),
            fecha_inicio=timezone.localdate(),
            emitido=True,
        )
        andres = self._est('Andres Prueba', '573001110085')
        andres.wa_optin_origen = 'habeas'
        andres.save(update_fields=['wa_optin_origen'])
        with self.settings(EKI_ANALITICA_EXCLUIR_TELEFONOS=['573001110085']):
            data = uso_plataforma(self.org)
        self.assertEqual(data['registrados'], 5)
        self.assertEqual(data['certificados'], 1)
        self.assertEqual(data['finalizacion_n'], 1)

    def test_cajas_con_definicion_real(self):
        data = uso_plataforma(self.org)
        self.assertEqual(data['registrados'], 5)
        self.assertEqual(data['en_curso'], 3)
        self.assertEqual(data['certificados'], 1)
        self.assertEqual(data['finalizacion_n'], 1)
        self.assertEqual(data['finalizacion_pct'], 20.0)
        self.assertEqual(data['no_inicio_pct'], 20.0)
        self.assertEqual(data['no_inicio_n'], 1)
        # Beto en curso sin actividad reciente (40 días) → abandono 2 semanas.
        # Ana activa, Eva activa por WA, Beto frío → 1 de 3.
        self.assertEqual(data['abandono_2s_n'], 1)
        self.assertEqual(data['abandono_2s_base'], 3)
        self.assertEqual(data['abandono_2s_pct'], round(100 / 3, 1))
        self.assertEqual(data['activos_mes'], 2)
        # Retorno sobre histórico de curso: Beto y Eva tenían actividad >30d; Eva volvió.
        self.assertEqual(data['retorno_pct'], 50.0)
        self.assertEqual(data['retorno_n'], 1)
        self.assertEqual(data['retorno_base'], 2)
        # Ana, Beto, Caro y Eva avanzaron alguna vez. Dani no. No es «este mes».
        self.assertEqual(data['uso_n'], 4)
        self.assertEqual(data['uso_plataforma_n'], 4)
        self.assertEqual(data['uso_agentes_n'], 0)
        self.assertEqual(data['uso_pct'], 80.0)
        self.assertGreater(data['serie_activos'][0]['valor'], 0)
        self.assertGreater(data['serie_abandonos'][0]['valor'], 0)
        self.assertGreater(data['serie_uso'][0]['valor'], 0)
        self.assertGreater(data['serie_culminacion'][0]['valor'], 0)
        self.assertEqual(data['serie_abandonos'][-1]['valor'], 1)
        self.assertEqual(data['serie_activos'][-1]['valor'], 3)
        self.assertEqual(data['serie_culminacion'][-1]['valor'], 1)
        self.assertNotIn('respuesta', data)

    def test_culminacion_mensual_cuenta_persona_una_vez(self):
        ahora = timezone.now()
        otro = Curso.objects.create(nombre='Curso dos', cliente=self.org, activo=True)
        progreso = ProgresoEstudiante.objects.create(
            estudiante=self.caro, curso=otro, completado=True,
            fecha_ultimo_avance=ahora,
        )
        # update evita la señal que emite el diploma al guardar fecha_completado.
        ProgresoEstudiante.objects.filter(pk=progreso.pk).update(fecha_completado=ahora)
        data = uso_plataforma(self.org)
        self.assertEqual(data['serie_culminacion'][-1]['valor'], 1)

    def test_culminacion_sin_fecha_usa_certificado(self):
        ProgresoEstudiante.objects.filter(estudiante=self.caro, curso=self.propio).update(
            fecha_completado=None,
        )
        Certificado.objects.filter(estudiante=self.caro, curso=self.propio).update(
            fecha_completado=timezone.localdate(),
        )
        data = uso_plataforma(self.org)
        self.assertEqual(data['serie_culminacion'][-1]['valor'], 1)

    def test_serie_no_muestra_ceros_antes_del_primer_dato(self):
        self.assertEqual(
            _serie_desde_primer_dato([('jul', 0), ('ago', 0), ('sep', 0), ('oct', 0), ('nov', 37), ('dic', 6)]),
            [('nov', 37), ('dic', 6)],
        )
        self.assertEqual(
            _serie_desde_primer_dato([('jul', 0), ('ago', 0), ('nov', 8), ('dic', 0)]),
            [('nov', 8), ('dic', 0)],
        )
        self.assertEqual(
            _serie_desde_primer_dato([('jul', 0), ('ago', 0)]),
            [('jul', 0), ('ago', 0)],
        )

    def test_uso_historico_incluye_agente_antiguo(self):
        viejo = WhatsappLog.objects.create(
            telefono=self.dani.telefono,
            mensaje='hola nat',
            tipo='INCOMING',
            estudiante=self.dani,
            agente_usado='BOT_COMERCIAL',
        )
        WhatsappLog.objects.filter(pk=viejo.pk).update(
            fecha=timezone.now() - timedelta(days=200),
        )
        data = uso_plataforma(self.org)
        self.assertEqual(data['uso_agentes_n'], 1)
        self.assertEqual(data['uso_n'], 5)
        self.assertEqual(data['uso_pct'], 100.0)

    def test_sin_registrados_no_inventa_porcentaje(self):
        vacia = Cliente.objects.create(
            nombre='Vacia',
            contacto_principal='B',
            email='vacia@test.com',
            telefono='573009990001',
            activo=True,
        )
        data = uso_plataforma(vacia)
        self.assertEqual(data['registrados'], 0)
        self.assertIsNone(data['no_inicio_pct'])
        self.assertIsNone(data['abandono_2s_pct'])
        self.assertIsNone(data['retorno_pct'])
        self.assertIsNone(data['uso_pct'])
        self.assertEqual(data['finalizacion_n'], 0)
        self.assertIsNone(data['finalizacion_pct'])

    def test_pagina_muestra_menu_y_cajas(self):
        user = User.objects.create_user('uso_admin', 'u@t.com', 'pass')
        PortalUsuario.objects.create(user=user, organizacion=self.org, rol='admin')
        http = Client()
        http.post('/portal/login/', {'username': 'uso_admin', 'password': 'pass'})
        r = http.get('/portal/analitica/')
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertIn('id="analitica-sub"', html)
        self.assertIn('Uso de plataforma', html)
        for etiqueta in (
            'Registrados', 'En curso (avance real)', 'Certificados', 'Tasa de no inicio',
            'Tasa de abandono 2 semanas', 'Activos este mes',
            'Tasa de retorno', 'Uso del producto', 'Uso de agentes',
            'Tasa de inicio', 'Culminación sobre iniciadores', 'Culminación sobre aceptantes',
        ):
            self.assertIn(etiqueta, html)
        self.assertLess(
            html.index('Culminación sobre aceptantes'),
            html.index('Culminación sobre iniciadores'),
        )
        self.assertNotIn('Tasa de finalización', html)
        self.assertNotIn('Tiempo de respuesta', html)
        self.assertIn('Activos por mes', html)
        self.assertIn('Sin avance por mes', html)
        self.assertIn('Culminación por mes', html)
        self.assertIn('Personas que terminaron, por mes.', html)
        self.assertNotIn('Exploración: conteos por mes', html)
        self.assertIn('justify-content: flex-start', html)
        self.assertIn('gap: 2.5px', html)
        self.assertIn('grid-template-columns: repeat(2, minmax(0, 1fr))', html)
        self.assertIn('20.0%', html)
        self.assertIn('/portal/analitica/nps/', html)
        hab = http.get('/portal/analitica/?s=habilidades')
        self.assertEqual(hab.status_code, 200)
        cuerpo = hab.content.decode()
        self.assertIn('id="ana-habilidades"', cuerpo)
        self.assertIn('id="ana-uso" aria-labelledby="ana-uso-title" hidden', cuerpo)


class EnCursoPersonasTests(TestCase):
    def test_dos_cursos_abiertos_cuentan_una_persona(self):
        """Dos inscripciones con avance de la misma persona cuentan 1; sin avance, 0."""
        org = Cliente.objects.create(
            nombre='Dos cursos',
            contacto_principal='C',
            email='dos-cursos@test.com',
            telefono='573009990777',
            activo=True,
        )
        curso_a = Curso.objects.create(nombre='Curso A', cliente=org, activo=True)
        curso_b = Curso.objects.create(nombre='Curso B', cliente=org, activo=True)
        ahora = timezone.now()
        ana = Estudiante.objects.create(
            nombre='Ana',
            cedula='770001',
            telefono='573001770001',
            cliente=org,
            activo=True,
        )
        beto = Estudiante.objects.create(
            nombre='Beto',
            cedula='770002',
            telefono='573001770002',
            cliente=org,
            activo=True,
        )
        ProgresoEstudiante.objects.create(
            estudiante=ana, curso=curso_a, completado=False, fecha_ultimo_avance=ahora,
        )
        ProgresoEstudiante.objects.create(
            estudiante=ana, curso=curso_b, completado=False, fecha_ultimo_avance=ahora,
        )
        ProgresoEstudiante.objects.create(
            estudiante=beto, curso=curso_a, completado=False, fecha_ultimo_avance=None,
        )

        uso = uso_plataforma(org)
        resumen = resumen_dashboard_rapido(org)
        self.assertEqual(uso['en_curso'], 1)
        self.assertEqual(resumen['en_curso'], 1)
        self.assertEqual(resumen['total_inscritos'], 3)
        self.assertEqual(resumen['finalizados'], 0)
