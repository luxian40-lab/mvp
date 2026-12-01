"""Re-dispara un turno Meta como si la persona hubiera escrito Continuemos.

Sin --confirmar solo diagnostica (dry-run): ficha, progreso, último log y la
línea (`phone_id`) del último envío. Con --confirmar usa esa línea (o
`--phone-id` si se fuerza). No inventa la línea 1.
"""
from __future__ import annotations

import time
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

CUERPO_DEFAULT = 'continuemos'


def _digitos(valor: str) -> str:
    from core.agentes.nati import normalizar_telefono_whatsapp

    return normalizar_telefono_whatsapp(str(valor or ''))


def _phone_id_del_ultimo_log(variantes: list[str]) -> str:
    from core.models import WhatsappLog

    ultimo = (
        WhatsappLog.objects.filter(telefono__in=variantes)
        .exclude(phone_id='')
        .exclude(phone_id__isnull=True)
        .order_by('-id')
        .first()
    )
    return str(getattr(ultimo, 'phone_id', '') or '').strip()


def _clasificar(est, prog, ultimo) -> str:
    """Etiqueta corta para el dry-run. Sin teléfonos."""
    if est.estado_chat == 'ESPERANDO_HABEAS_DATA' and not est.acepto_terminos:
        return 'habeas'
    ctx = est.contexto_temporal or {}
    if ctx.get('_leccion_enviando'):
        return 'lock_leccion'
    if ultimo is not None:
        msg = (ultimo.mensaje or '').lower()
        if 'problema técnico' in msg:
            return 'problema_tecnico'
        if ultimo.error_codigo:
            return f'error_meta:{ultimo.error_codigo}'
        if ultimo.estado == 'PENDING':
            return 'pending'
    if prog is None:
        return 'sin_progreso'
    if prog.completado:
        return 'curso_cerrado'
    return 'progreso_abierto'


class Command(BaseCommand):
    help = (
        'Repara turnos Meta trabados reenviando Continuemos por la línea del '
        'último log. Uso: reparar_turno_whatsapp 573... [--confirmar]'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            'telefonos',
            nargs='+',
            help='E164 o sufijo de 10 dígitos (Colombia).',
        )
        parser.add_argument(
            '--confirmar',
            action='store_true',
            help='Sin esto solo diagnostica; no llama al menú ni envía WhatsApp.',
        )
        parser.add_argument(
            '--phone-id',
            default='',
            help='Fuerza phone_id Meta. Vacío = línea del último log con phone_id.',
        )
        parser.add_argument(
            '--cuerpo',
            default=CUERPO_DEFAULT,
            help=f'Texto inbound simulado (default {CUERPO_DEFAULT!r}).',
        )

    def handle(self, *args, **options):
        from core.agentes.nati import normalizar_telefono_whatsapp
        from core.canal.sandbox_canal import phone_ids_meta
        from core.canal.telefono import variantes_telefono
        from core.models import Estudiante, ProgresoEstudiante, WhatsappLog
        from core.views.webhook_meta import _aplicar_sandbox_menu

        phone_id_forzado = str(options['phone_id'] or '').strip()
        cuerpo = str(options['cuerpo'] or CUERPO_DEFAULT).strip() or CUERPO_DEFAULT
        confirmar = bool(options['confirmar'])
        lineas = set(phone_ids_meta())
        if phone_id_forzado and phone_id_forzado not in lineas:
            raise CommandError(
                f'phone_id={phone_id_forzado!r} no está en las líneas Meta configuradas.'
            )

        ok = 0
        for bruto in options['telefonos']:
            digitos = _digitos(bruto)
            if not digitos:
                self.stderr.write(f'salto bruto={bruto!r}: teléfono vacío')
                continue
            variantes = variantes_telefono(digitos)
            est = (
                Estudiante.objects.filter(telefono__in=variantes)
                .order_by('-id')
                .first()
            )
            if est is None:
                self.stderr.write(f'salto tel=…{digitos[-4:]}: sin ficha Estudiante')
                continue
            tel = normalizar_telefono_whatsapp(est.telefono) or digitos
            prog = (
                ProgresoEstudiante.objects.filter(estudiante=est)
                .select_related('curso', 'modulo_actual')
                .order_by('-fecha_ultimo_avance', '-id')
                .first()
            )
            ultimo = (
                WhatsappLog.objects.filter(telefono__in=variantes)
                .order_by('-id')
                .first()
            )
            phone_id = phone_id_forzado or _phone_id_del_ultimo_log(variantes)
            causa = _clasificar(est, prog, ultimo)

            self.stdout.write('---')
            self.stdout.write(
                f'est_id={est.id} estado_chat={est.estado_chat} '
                f'causa={causa} phone_id={phone_id or "-"}'
            )
            if prog is None:
                self.stdout.write('progreso=ninguno')
            else:
                mod = prog.modulo_actual
                self.stdout.write(
                    f'progreso curso_id={prog.curso_id} '
                    f'modulo={getattr(mod, "orden", None)} '
                    f'paso={prog.paso_actual_modulo} completado={prog.completado}'
                )
            if ultimo is not None:
                self.stdout.write(
                    f'ultimo_log id={ultimo.id} tipo={ultimo.tipo} '
                    f'estado={ultimo.estado} err={ultimo.error_codigo or "-"} '
                    f'log_phone_id={ultimo.phone_id or "-"}'
                )
            if not confirmar:
                self.stdout.write('dry-run: falta --confirmar')
                continue
            if not phone_id:
                self.stderr.write(
                    f'salto est_id={est.id}: sin phone_id en logs; pase --phone-id'
                )
                continue
            if phone_id not in lineas:
                self.stderr.write(
                    f'salto est_id={est.id}: phone_id={phone_id!r} no está en líneas Meta'
                )
                continue

            sid = f'eki.repair.{tel[-4:]}.{int(time.time())}'
            inbound = {
                'From': f'whatsapp:+{tel}',
                'To': 'whatsapp:+570000000000',
                'Body': cuerpo,
                'MessageSid': sid,
                '_eki_proveedor': 'meta',
                '_eki_phone_number_id': phone_id,
            }
            antes = timezone.now()
            resp = _aplicar_sandbox_menu(inbound)
            if resp is None:
                self.stderr.write(f'est_id={est.id}: menú devolvió None (no manejó)')
                continue
            enviado = (
                WhatsappLog.objects.filter(
                    telefono__in=variantes,
                    tipo='SENT',
                    fecha__gte=antes - timedelta(seconds=2),
                )
                .order_by('-id')
                .first()
            )
            if enviado is None:
                self.stderr.write(f'est_id={est.id}: menú corrió pero no hay SENT nuevo')
                continue
            tech = 'problema técnico' in (enviado.mensaje or '')
            self.stdout.write(
                f'REPARADO est_id={est.id} log={enviado.id} estado={enviado.estado} '
                f'err={enviado.error_codigo or "-"} tech={tech} '
                f'phone_id={enviado.phone_id or phone_id}'
            )
            if not tech and not enviado.error_codigo:
                ok += 1
        if confirmar:
            self.stdout.write(f'listos_sin_error={ok}')
        else:
            self.stdout.write('Fin dry-run. Repite con --confirmar para enviar.')
