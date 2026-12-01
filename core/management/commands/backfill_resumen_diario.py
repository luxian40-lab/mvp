"""Backfill de ResumenDiarioCurso."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.analitica.resumen_diario_service import actualizar_resumen_cliente


class Command(BaseCommand):
    help = 'Recalcula resúmenes diarios (--dias 90, opcional --cliente ID).'

    def add_arguments(self, parser):
        parser.add_argument('--dias', type=int, default=90, help='Días hacia atrás desde ayer local.')
        parser.add_argument('--cliente', type=int, default=None, help='Solo este cliente.')

    def handle(self, *args, **options):
        dias = max(1, options['dias'])
        cliente_id = options['cliente']
        fin = timezone.localdate() - timedelta(days=1)
        inicio = fin - timedelta(days=dias - 1)

        from core.models import Cliente

        clientes = [cliente_id] if cliente_id else list(Cliente.objects.values_list('id', flat=True))
        filas = 0
        for cid in clientes:
            d = inicio
            while d <= fin:
                filas += actualizar_resumen_cliente(cid, d)
                d += timedelta(days=1)
        self.stdout.write(self.style.SUCCESS(f'clientes={len(clientes)} filas_actualizadas={filas}'))