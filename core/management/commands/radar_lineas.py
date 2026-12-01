"""Señales de las líneas, solo lectura. No envía ni escribe.

    python manage.py radar_lineas

Umbrales revisados el 19 de noviembre de 2026: un media por Twilio, un
PENDING de más de 2 horas, o más de 2 «problema técnico momentáneo» en el
día es rojo. Uno o dos de esos textos, «No entendí», habeas en espera y
notas 1–6 de la semana son amarillo.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone


class Command(BaseCommand):
    help = 'Cuenta señales de fallo de las líneas (solo lectura, sin teléfonos).'

    def handle(self, *args, **options):
        from core.models import Estudiante, NotaCierreCurso, WhatsappLog

        ahora = timezone.now()
        desde = ahora - timedelta(hours=24)
        pendiente_antes = ahora - timedelta(hours=2)
        semana = ahora - timedelta(days=7)
        enviados = WhatsappLog.objects.filter(tipo='SENT', fecha__gte=desde)
        media_twilio = enviados.filter(canal='twilio').filter(
            Q(agente_usado='REENVIAR_MEDIA')
            | Q(mensaje__icontains='.mp4')
            | Q(mensaje__icontains='.pdf')
        ).count()
        no_entendi = enviados.filter(mensaje__startswith='No entendí').count()
        problema = enviados.filter(mensaje__icontains='problema técnico momentáneo').count()
        pending = WhatsappLog.objects.filter(
            tipo='SENT',
            estado='PENDING',
            fecha__gte=desde,
            fecha__lt=pendiente_antes,
        ).count()
        habeas = Estudiante.objects.filter(
            activo=True,
            estado_chat='ESPERANDO_HABEAS_DATA',
        ).count()
        detractores = NotaCierreCurso.objects.filter(fecha__gte=semana, nota__lte=6).count()
        if media_twilio or pending or problema > 2:
            tono = 'ROJO'
        elif problema or no_entendi or habeas or detractores:
            tono = 'AMARILLO'
        else:
            tono = 'VERDE'
        self.stdout.write(tono)
        self.stdout.write(f'media_twilio_24h={media_twilio}')
        self.stdout.write(f'no_entendi_24h={no_entendi}')
        self.stdout.write(f'problema_tecnico_24h={problema}')
        self.stdout.write(f'pending_viejos_24h={pending}')
        self.stdout.write(f'habeas_espera={habeas}')
        self.stdout.write(f'detractores_7d={detractores}')
