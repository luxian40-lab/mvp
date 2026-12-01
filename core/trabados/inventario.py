"""Inventario de trabados por causa × línea Meta (corte T0 del plan de estabilización).

Solo lee. No escribe, no envía, no toca locks. Cada alumno cuenta una vez por causa.
Las causas y su definición están en docs/PLAN_MODULARIDAD_EKI.md (Corte T).

Aproximaciones declaradas (T0):
- `ventana_sin_retoma` mide "sin entrante hace más de N horas y progreso abierto". No mira
  si el push libre o una plantilla estaban disponibles.
- `asesoria_sin_retorno` mide "sesión sandbox en modo asesoría y progreso abierto". No mira
  si hubo puerta Continuemos después.
- La línea de cada alumno es el `phone_id` del log más reciente que lo tenga.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

CAUSAS = (
    'lock_leccion',
    'problema_tecnico',
    'error_meta_p0',
    'habeas',
    'asesoria_sin_retorno',
    'pending_viejo',
    'ventana_sin_retoma',
)
SIN_LINEA = 'sin_linea'
TEXTO_PROBLEMA_TECNICO = 'problema técnico momentáneo'


def _clave_telefono(telefono: str) -> str:
    """Últimos 10 dígitos: iguala '+57…', '57…' y '3…' del mismo número."""
    return re.sub(r'\D', '', telefono or '')[-10:]


def _codigo_meta_p0(codigo: str) -> bool:
    codigo = (codigo or '').strip()
    return bool(codigo) and codigo in settings.TRABADOS_CODIGOS_META_P0


def _candidatos(cliente_id=None):
    from core.models import Estudiante, ProgresoEstudiante

    abiertos = set(
        ProgresoEstudiante.objects.filter(completado=False).values_list('estudiante_id', flat=True)
    )
    qs = Estudiante.objects.filter(
        Q(id__in=abiertos, activo=True) | Q(estado_chat='ESPERANDO_HABEAS_DATA'),
    )
    if cliente_id:
        qs = qs.filter(cliente_id=cliente_id)
    return qs.only('id', 'telefono', 'estado_chat', 'acepto_terminos', 'contexto_temporal'), abiertos


def _barrer_logs(estudiante_ids, ahora):
    """Un recorrido por los logs de los candidatos, del más nuevo al más viejo."""
    from core.models import WhatsappLog

    linea_de: dict[int, str] = {}
    ultimo_entrante = {}
    ultimo_saliente = {}
    pendiente_viejo: set[int] = set()
    corte_pendiente = ahora - timedelta(hours=settings.TRABADOS_PENDING_HORAS)

    qs = (
        WhatsappLog.objects.filter(estudiante_id__in=estudiante_ids)
        .order_by('estudiante_id', '-fecha')
        .values_list('estudiante_id', 'tipo', 'estado', 'fecha', 'mensaje', 'error_codigo', 'phone_id')
    )
    for eid, tipo, estado, fecha, mensaje, error_codigo, phone_id in qs.iterator(chunk_size=2000):
        if phone_id and eid not in linea_de:
            linea_de[eid] = phone_id
        if tipo == 'INCOMING' and eid not in ultimo_entrante:
            ultimo_entrante[eid] = fecha
        if tipo == 'SENT':
            if eid not in ultimo_saliente:
                ultimo_saliente[eid] = {'mensaje': mensaje or '', 'error_codigo': error_codigo or ''}
            if estado == 'PENDING' and fecha < corte_pendiente:
                pendiente_viejo.add(eid)
    return linea_de, ultimo_entrante, ultimo_saliente, pendiente_viejo


def inventario_trabados(*, ahora=None, cliente_id=None) -> dict:
    """Devuelve conteos por causa y línea. Sin teléfonos ni ids en el resultado."""
    from core.models import SandboxCanalSesion

    ahora = ahora or timezone.now()
    ahora_ts = ahora.timestamp()
    lock_seg = settings.TRABADOS_LOCK_LECCION_SEG
    ventana = timedelta(hours=settings.TRABADOS_VENTANA_HORAS)

    candidatos, abiertos = _candidatos(cliente_id)
    lista = list(candidatos)
    ids = [e.id for e in lista]
    linea_de, ultimo_entrante, ultimo_saliente, pendiente_viejo = _barrer_logs(ids, ahora)

    en_asesoria = {
        _clave_telefono(t)
        for t in SandboxCanalSesion.objects.filter(modo='asesoria').values_list('telefono', flat=True)
    }

    por_causa: dict[str, Counter] = {causa: Counter() for causa in CAUSAS}
    total_por_linea: Counter = Counter()
    sin_causa: Counter = Counter()
    por_grupo = defaultdict(int)

    for est in lista:
        linea = linea_de.get(est.id, SIN_LINEA)
        abierto = est.id in abiertos
        causas = set()
        ctx = est.contexto_temporal or {}
        saliente = ultimo_saliente.get(est.id, {})
        entrante = ultimo_entrante.get(est.id)

        if est.estado_chat == 'ESPERANDO_HABEAS_DATA' and not est.acepto_terminos:
            causas.add('habeas')
        if abierto:
            if ctx.get('_leccion_enviando') and (
                ahora_ts - float(ctx.get('_ts_leccion') or 0) > lock_seg
            ):
                causas.add('lock_leccion')
            if TEXTO_PROBLEMA_TECNICO in saliente.get('mensaje', '').lower():
                causas.add('problema_tecnico')
            if _codigo_meta_p0(saliente.get('error_codigo', '')):
                causas.add('error_meta_p0')
            if _clave_telefono(est.telefono) in en_asesoria:
                causas.add('asesoria_sin_retorno')
            if est.id in pendiente_viejo:
                causas.add('pending_viejo')
            if entrante is None or ahora - entrante > ventana:
                causas.add('ventana_sin_retoma')

        if not abierto and 'habeas' not in causas:
            continue

        total_por_linea[linea] += 1
        for causa in causas:
            por_causa[causa][linea] += 1
        if not causas:
            sin_causa[linea] += 1
        por_grupo['con_causa' if causas else 'sin_causa'] += 1

    return {
        'ahora': ahora.isoformat(),
        'cliente_id': cliente_id,
        'candidatos': len(lista),
        'total_por_linea': dict(total_por_linea),
        'por_causa': {causa: dict(por_causa[causa]) for causa in CAUSAS},
        'sin_causa_por_linea': dict(sin_causa),
        'alumnos_con_causa': por_grupo['con_causa'],
        'alumnos_sin_causa': por_grupo['sin_causa'],
    }
