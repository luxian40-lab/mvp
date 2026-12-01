"""Conteo mensual de errores Meta por código × línea. Solo lectura, sin teléfonos.

    python manage.py causas_meta --dias 30
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Count
from django.utils import timezone


class Command(BaseCommand):
    help = 'Cuenta SENT con error_codigo por phone_id (sin teléfonos).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dias',
            type=int,
            default=30,
            help='Ventana hacia atrás en días (default 30).',
        )

    def handle(self, *args, **options):
        from core.models import WhatsappLog

        dias = max(1, int(options['dias'] or 30))
        desde = timezone.now() - timedelta(days=dias)
        qs = (
            WhatsappLog.objects.filter(tipo='SENT', fecha__gte=desde)
            .exclude(error_codigo='')
            .exclude(error_codigo__isnull=True)
            .values('phone_id', 'error_codigo')
            .annotate(n=Count('id'))
            .order_by('phone_id', '-n', 'error_codigo')
        )
        self.stdout.write(f'causas_meta dias={dias}')
        total = 0
        for fila in qs:
            linea = fila['phone_id'] or 'sin_linea'
            self.stdout.write(f'linea={linea} codigo={fila["error_codigo"]} n={fila["n"]}')
            total += fila['n']
        self.stdout.write(f'total={total}')
