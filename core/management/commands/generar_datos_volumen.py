"""Semilla de volumen acotada para EXPLAIN en base de prueba (no producción)."""

import uuid

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.management.db_prueba_guard import asegurar_base_prueba_para_volumen
from core.models import Estudiante, EstudianteEventoAprendizaje, WhatsappLog

_TOPE_HARD = 5000
_LOTE = 500


class Command(BaseCommand):
    help = (
        'Inserta WhatsappLog y/o EstudianteEventoAprendizaje en la base de prueba '
        f'(máx. {_TOPE_HARD} por flag). Solo localhost + nombre con "test".'
    )

    def add_arguments(self, parser):
        parser.add_argument('--logs', type=int, default=0, help='Filas WhatsappLog a insertar.')
        parser.add_argument('--eventos', type=int, default=0, help='Filas EstudianteEventoAprendizaje.')

    def handle(self, *args, **options):
        asegurar_base_prueba_para_volumen()
        n_logs = min(max(0, options['logs'] or 0), _TOPE_HARD)
        n_eventos = min(max(0, options['eventos'] or 0), _TOPE_HARD)
        if n_logs == 0 and n_eventos == 0:
            self.stdout.write('Nada que insertar (use --logs y/o --eventos).')
            return

        estudiante = Estudiante.objects.order_by('pk').first()
        if estudiante is None:
            raise CommandError('No hay estudiantes en la base; cree al menos uno antes.')

        ahora = timezone.now()
        logs_creados = 0
        if n_logs:
            logs_creados = self._insertar_logs(n_logs, estudiante.pk, ahora)

        eventos_creados = 0
        if n_eventos:
            eventos_creados = self._insertar_eventos(n_eventos, estudiante, ahora)

        self.stdout.write(
            self.style.SUCCESS(
                f'whatsapplog+={logs_creados} eventos_aprendizaje+={eventos_creados}'
            )
        )

    def _insertar_logs(self, total: int, estudiante_id: int, ahora) -> int:
        creados = 0
        canal = 'meta'
        tipo = 'INCOMING'
        while creados < total:
            lote = min(_LOTE, total - creados)
            filas = [
                WhatsappLog(
                    telefono='573009990000',
                    mensaje=f'volumen-test-{creados + i}',
                    mensaje_id=f'vol-{uuid.uuid4().hex}',
                    estado='DELIVERED',
                    tipo=tipo,
                    canal=canal,
                    fecha=ahora,
                    estudiante_id=estudiante_id,
                )
                for i in range(lote)
            ]
            with transaction.atomic():
                WhatsappLog.objects.bulk_create(filas, batch_size=_LOTE)
            creados += lote
        return creados

    def _insertar_eventos(self, total: int, estudiante: Estudiante, ahora) -> int:
        creados = 0
        tipo = EstudianteEventoAprendizaje.TIPO_LISTO_RECIBIDO
        while creados < total:
            lote = min(_LOTE, total - creados)
            filas = [
                EstudianteEventoAprendizaje(
                    estudiante=estudiante,
                    cliente_id=estudiante.cliente_id,
                    tipo=tipo,
                    canal='whatsapp',
                    created_at=ahora,
                )
                for _ in range(lote)
            ]
            with transaction.atomic():
                EstudianteEventoAprendizaje.objects.bulk_create(filas, batch_size=_LOTE)
            creados += lote
        return creados