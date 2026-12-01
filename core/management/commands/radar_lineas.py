"""Señales de las líneas, solo lectura. No envía ni escribe.

    python manage.py radar_lineas

Umbrales revisados el 19 de noviembre de 2026: un media por Twilio, un
PENDING de más de 2 horas, o más de 2 «problema técnico momentáneo» en el
día es rojo. Uno o dos de esos textos, «No entendí», habeas en espera y
notas 1–6 de la semana son amarillo.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db.models import Count, Q
from django.utils import timezone

SIN_LINEA = 'sin_linea'

# Remedios cortos por acción de META_ERROR_ACCIONES (Corte M3).
REMEDIO_POR_ACCION = {
    'ventana_cerrada': 'plantilla Utility de la linea; no texto libre',
    'pausar_cuenta': 'pausar campanas de esa WABA; revisar Manager',
    'no_reintentar': 'no reintentar ese destino',
    'media_fallida': 'preflight media MIME/tamano; tip reenvia',
    'token_invalido': 'parar envio; rotar token',
    'plantilla_fallida': 'plantilla APPROVED/params en WABA de la linea',
    'reintentar': '1 reintento + bucket mps',
}


def remedio_de(codigo: str) -> str:
    acciones = getattr(settings, 'META_ERROR_ACCIONES', {}) or {}
    accion = str(acciones.get(str(codigo), '') or '')
    return REMEDIO_POR_ACCION.get(accion, accion or 'ver META_ERROR_ACCIONES')


def p0_por_linea(desde):
    """Errores Meta de la lista P0 desde `desde`, por línea (`phone_id`). Solo lectura.

    Devuelve (por_linea, sin_linea): por_linea = {phone_id: {codigo: n}},
    sin_linea = {codigo: n} para errores sin `phone_id`.
    """
    from core.models import WhatsappLog

    codigos = sorted(settings.TRABADOS_CODIGOS_META_P0)
    filas = (
        WhatsappLog.objects.filter(
            tipo='SENT', fecha__gte=desde, error_codigo__in=codigos,
        )
        .values('phone_id', 'error_codigo')
        .annotate(n=Count('id'))
        .order_by('phone_id', 'error_codigo')
    )
    por_linea, sin_linea = {}, {}
    for fila in filas:
        if fila['phone_id']:
            por_linea.setdefault(fila['phone_id'], {})[fila['error_codigo']] = fila['n']
        else:
            sin_linea[fila['error_codigo']] = fila['n']
    return por_linea, sin_linea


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
        por_linea, sin_linea = p0_por_linea(desde)
        p0_total = sum(sum(d.values()) for d in por_linea.values()) + sum(sin_linea.values())
        if media_twilio or pending or problema > 2 or p0_total:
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
        self._escribir_p0_por_linea(por_linea, sin_linea)

    def _escribir_p0_por_linea(self, por_linea, sin_linea):
        vistos = set()
        for linea in sorted(por_linea):
            detalle = ','.join(f'{c}:{n}' for c, n in sorted(por_linea[linea].items()))
            total = sum(por_linea[linea].values())
            self.stdout.write(f'p0_linea={linea} total={total} codigos={detalle}')
            for codigo in por_linea[linea]:
                if codigo not in vistos:
                    vistos.add(codigo)
                    self.stdout.write(f'remedio codigo={codigo} -> {remedio_de(codigo)}')
        if sin_linea:
            detalle = ','.join(f'{c}:{n}' for c, n in sorted(sin_linea.items()))
            self.stdout.write(f'p0_{SIN_LINEA} total={sum(sin_linea.values())} codigos={detalle}')
            for codigo in sin_linea:
                if codigo not in vistos:
                    vistos.add(codigo)
                    self.stdout.write(f'remedio codigo={codigo} -> {remedio_de(codigo)}')
