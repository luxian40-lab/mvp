"""Admin estudiantes — ventana 24 h Meta / WhatsappLog (A2 P0-2)."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core.admin.estudiantes import clasificar_estudiantes_ventana_meta_24h
from core.models import Estudiante, WhatsappLog


class ClasificarVentanaMeta24hTests(TestCase):
    def setUp(self):
        self.activo_reciente = Estudiante.objects.create(
            cedula='A2WA01', nombre='Activo', telefono='573001119911', activo=True,
        )
        self.inactivo_viejo = Estudiante.objects.create(
            cedula='A2WA02', nombre='Inactivo', telefono='573001119912', activo=True,
        )
        self.solo_enviado = Estudiante.objects.create(
            cedula='A2WA03', nombre='SoloSent', telefono='573001119913', activo=True,
        )
        ahora = timezone.now()
        log_act = WhatsappLog.objects.create(
            telefono=self.activo_reciente.telefono,
            mensaje='hola',
            tipo='INCOMING',
            estudiante=self.activo_reciente,
        )
        WhatsappLog.objects.filter(pk=log_act.pk).update(fecha=ahora - timedelta(hours=2))
        log_inact = WhatsappLog.objects.create(
            telefono=self.inactivo_viejo.telefono,
            mensaje='hola',
            tipo='INCOMING',
            estudiante=self.inactivo_viejo,
        )
        WhatsappLog.objects.filter(pk=log_inact.pk).update(fecha=ahora - timedelta(hours=30))
        WhatsappLog.objects.create(
            telefono=self.solo_enviado.telefono,
            mensaje='nosotros',
            tipo='SENT',
            estudiante=self.solo_enviado,
        )

    def test_clasificacion_incoming_y_sent(self):
        qs = Estudiante.objects.filter(
            cedula__in=['A2WA01', 'A2WA02', 'A2WA03'],
        ).order_by('cedula')
        activos, inactivos, sin_interaccion = clasificar_estudiantes_ventana_meta_24h(qs)
        activos_cedulas = {f['estudiante'].cedula for f in activos}
        inactivos_cedulas = {f['estudiante'].cedula for f in inactivos}
        sin_cedulas = {e.cedula for e in sin_interaccion}
        self.assertEqual(activos_cedulas, {'A2WA01'})
        self.assertEqual(inactivos_cedulas, {'A2WA02'})
        self.assertEqual(sin_cedulas, {'A2WA03'})