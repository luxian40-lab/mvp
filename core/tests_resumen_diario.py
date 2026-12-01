"""Tests P7 slice 1: ResumenDiarioCurso."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.analitica.models_resumen_diario import ResumenDiarioCurso
from core.analitica.resumen_diario_service import (
    actualizar_resumen_diario_curso,
    comparar_resumen_con_vivo,
)
from core.models import (
    Cliente,
    Curso,
    Estudiante,
    EstudianteEventoAprendizaje,
    Modulo,
    ProgresoEstudiante,
    WhatsappLog,
)


class ResumenDiarioTests(TestCase):
    def setUp(self):
        self.cli = Cliente.objects.create(
            nombre='Res Org',
            contacto_principal='A',
            email='res@test.com',
            telefono='573008880001',
            activo=True,
        )
        self.curso = Curso.objects.create(nombre='Curso Res', cliente=self.cli, activo=True)
        Modulo.objects.create(curso=self.curso, numero=1, titulo='M1', descripcion='', contenido='c')
        self.est = Estudiante.objects.create(
            cedula='res1',
            nombre='Res Uno',
            telefono='573008880002',
            cliente=self.cli,
            estado_chat='ACTIVO',
        )
        self.fecha = timezone.localdate()
        ayer = timezone.now() - timedelta(days=1)
        self.prog = ProgresoEstudiante.objects.create(
            estudiante=self.est,
            curso=self.curso,
            fecha_ultimo_avance=ayer,
        )
        ProgresoEstudiante.objects.filter(pk=self.prog.pk).update(fecha_inicio=ayer)

    def test_idempotencia_update_or_create(self):
        actualizar_resumen_diario_curso(self.cli.pk, self.curso.pk, self.fecha)
        actualizar_resumen_diario_curso(self.cli.pk, self.curso.pk, self.fecha)
        self.assertEqual(
            ResumenDiarioCurso.objects.filter(
                fecha=self.fecha,
                cliente_id=self.cli.pk,
                curso_id=self.curso.pk,
            ).count(),
            1,
        )

    def test_metricas_basicas_y_verificar(self):
        inicio, fin = timezone.now() - timedelta(hours=2), timezone.now() - timedelta(hours=1)
        EstudianteEventoAprendizaje.objects.create(
            estudiante=self.est,
            cliente=self.cli,
            curso=self.curso,
            tipo=EstudianteEventoAprendizaje.TIPO_LISTO_RECIBIDO,
        )
        EstudianteEventoAprendizaje.objects.filter(
            estudiante=self.est,
            tipo=EstudianteEventoAprendizaje.TIPO_LISTO_RECIBIDO,
        ).update(created_at=inicio)

        WhatsappLog.objects.create(
            telefono=self.est.telefono,
            mensaje='hola',
            tipo='INCOMING',
            estudiante=self.est,
            fecha=inicio,
        )
        WhatsappLog.objects.create(
            telefono=self.est.telefono,
            mensaje='ok',
            tipo='SENT',
            estudiante=self.est,
            estado='delivered',
            fecha=fin,
        )

        row = actualizar_resumen_diario_curso(self.cli.pk, self.curso.pk, self.fecha)
        self.assertGreaterEqual(row.inscritos, 1)
        self.assertGreaterEqual(row.listos_dia, 1)
        self.assertGreaterEqual(row.mensajes_entrantes, 1)
        self.assertGreaterEqual(row.mensajes_salientes, 1)
        self.assertEqual(comparar_resumen_con_vivo(self.cli.pk, self.fecha), [])

        out = StringIO()
        call_command(
            'verificar_resumen',
            cliente=self.cli.pk,
            fecha=self.fecha.isoformat(),
            stdout=out,
        )
        self.assertIn('sin diferencias', out.getvalue().lower())

    def test_comando_backfill(self):
        out = StringIO()
        call_command(
            'backfill_resumen_diario',
            dias=2,
            cliente=self.cli.pk,
            stdout=out,
        )
        self.assertGreaterEqual(
            ResumenDiarioCurso.objects.filter(cliente_id=self.cli.pk).count(),
            1,
        )
        self.assertIn('filas_actualizadas', out.getvalue())