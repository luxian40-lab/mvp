"""Anonimiza el cuerpo de WhatsappLog antiguos según LOG_RETENCION_DIAS (0 = no-op)."""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from core.models import WhatsappLog


class Command(BaseCommand):
    help = (
        'Vacía WhatsappLog.mensaje con fecha anterior a LOG_RETENCION_DIAS. '
        'Con LOG_RETENCION_DIAS=0 no modifica filas.'
    )

    def handle(self, *args, **options):
        dias = int(getattr(settings, 'LOG_RETENCION_DIAS', 0) or 0)
        if dias <= 0:
            self.stdout.write('LOG_RETENCION_DIAS=0: sin cambios.')
            return

        corte = timezone.now() - timedelta(days=dias)
        qs = WhatsappLog.objects.filter(fecha__lt=corte).exclude(
            Q(mensaje__isnull=True) | Q(mensaje=''),
        )
        actualizados = qs.update(mensaje='')
        self.stdout.write(self.style.SUCCESS(f'mensajes_anonimizados={actualizados} corte={corte.isoformat()}'))