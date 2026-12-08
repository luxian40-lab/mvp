"""Reenganche automático de estudiantes inactivos (P4-full). No toca reenganche_drip."""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger(__name__)
_BOGOTA = ZoneInfo('America/Bogota')
_AGENTE = 'reenganche_inactivos'


def inactivos_habilitado() -> bool:
    return bool(getattr(settings, 'REENGANCHE_INACTIVOS_ENABLED', False))


def _parse_hora(texto: str) -> tuple[int, int] | None:
    parte = (texto or '').strip()
    if ':' not in parte:
        return None
    h, m = parte.split(':', 1)
    try:
        return int(h), int(m)
    except ValueError:
        return None


def en_horario_silencio(ahora: datetime | None = None) -> bool:
    """True entre inicio y fin en America/Bogotá (p. ej. 20:00–07:00)."""
    ahora = ahora or timezone.now()
    local = ahora.astimezone(_BOGOTA).time()
    spec = (getattr(settings, 'WA_HORARIO_SILENCIO', '20:00-07:00') or '20:00-07:00').strip()
    if '-' not in spec:
        return False
    ini_txt, fin_txt = spec.split('-', 1)
    ini = _parse_hora(ini_txt)
    fin = _parse_hora(fin_txt)
    if not ini or not fin:
        return False
    from datetime import time as dt_time

    t_ini = dt_time(ini[0], ini[1])
    t_fin = dt_time(fin[0], fin[1])
    if t_ini > t_fin:
        return local >= t_ini or local < t_fin
    return t_ini <= local < t_fin


def plantilla_reenganche(estudiante_id: int) -> str:
    """Plantilla única o A/B estable por hash del estudiante."""
    unica = (
        getattr(settings, 'META_TEMPLATE_INACTIVOS_REENGANCHE', '')
        or getattr(settings, 'META_TEMPLATE_DRIP_REENGANCHE', '')
        or ''
    ).strip()
    if not getattr(settings, 'REENGANCHE_AB_ENABLED', False):
        return unica
    a = (getattr(settings, 'META_TEMPLATE_INACTIVOS_REENGANCHE_A', '') or '').strip()
    b = (getattr(settings, 'META_TEMPLATE_INACTIVOS_REENGANCHE_B', '') or '').strip()
    if not a or not b:
        return unica
    h = hashlib.sha256(str(estudiante_id).encode('utf-8')).hexdigest()
    return a if int(h, 16) % 2 == 0 else b


def _digitos(telefono: str) -> str:
    return ''.join(ch for ch in str(telefono or '') if ch.isdigit())


def _limite_semanal() -> int:
    try:
        return max(int(getattr(settings, 'WA_PROACTIVO_MAX_SEMANA', 3) or 3), 0)
    except (TypeError, ValueError):
        return 3


def envios_proactivos_semana(estudiante) -> int:
    from core.models import WhatsappLog

    desde = timezone.now() - timedelta(days=7)
    digitos = _digitos(getattr(estudiante, 'telefono', ''))
    if not digitos:
        return 0
    formas = {digitos, f'+{digitos}', f'whatsapp:+{digitos}', f'whatsapp:{digitos}'}
    return WhatsappLog.objects.filter(
        tipo='SENT',
        agente_usado=_AGENTE,
        fecha__gte=desde,
    ).filter(Q(telefono__in=formas) | Q(estudiante_id=estudiante.pk)).count()


def en_cooldown(estudiante, ahora: datetime | None = None) -> bool:
    from core.models import WhatsappLog

    ahora = ahora or timezone.now()
    try:
        dias = int(getattr(settings, 'REENGANCHE_INACTIVOS_COOLDOWN_DIAS', 5) or 5)
    except (TypeError, ValueError):
        dias = 5
    if dias <= 0:
        return False
    limite = ahora - timedelta(days=dias)
    digitos = _digitos(getattr(estudiante, 'telefono', ''))
    formas = {digitos, f'+{digitos}', f'whatsapp:+{digitos}', f'whatsapp:{digitos}'}
    return WhatsappLog.objects.filter(
        tipo='SENT',
        agente_usado=_AGENTE,
        fecha__gte=limite,
    ).filter(Q(telefono__in=formas) | Q(estudiante_id=estudiante.pk)).exists()


def candidatos_inactivos(ahora: datetime | None = None):
    from core.models import Estudiante, WhatsappLog

    ahora = ahora or timezone.now()
    try:
        dias = int(getattr(settings, 'DIAS_INACTIVIDAD_REENGANCHE', 14) or 14)
    except (TypeError, ValueError):
        dias = 14
    fecha_limite = ahora - timedelta(days=max(dias, 1))
    activos = WhatsappLog.objects.filter(
        fecha__gte=fecha_limite,
        tipo='INCOMING',
    ).values_list('telefono', flat=True).distinct()
    return (
        Estudiante.objects.filter(activo=True)
        .exclude(telefono__in=activos)
        .exclude(wa_optout_fecha__isnull=False)
        .filter(wa_optin_fecha__isnull=False)
        .filter(progreso_estudiante__completado=False)
        .distinct()
    )


def ejecutar(ahora: datetime | None = None) -> int:
    """
    Envía reenganche a inactivos elegibles. Devuelve cantidad enviada.
    Con REENGANCHE_INACTIVOS_ENABLED=false devuelve 0 sin efectos.
    """
    if not inactivos_habilitado():
        return 0
    ahora = ahora or timezone.now()
    if en_horario_silencio(ahora):
        logger.info('reenganche_inactivos_silencio')
        return 0
    from core.campanas.reenganche_meta import ventana_abierta
    from core.canal.sandbox_canal import enviar_meta, enviar_meta_plantilla
    from core.conversacion.consentimiento_wa import puede_recibir_plantilla

    try:
        limite_corrida = int(getattr(settings, 'REENGANCHE_INACTIVOS_LIMITE', 40) or 40)
    except (TypeError, ValueError):
        limite_corrida = 40
    tope_semana = _limite_semanal()
    idioma = (getattr(settings, 'META_TEMPLATE_DRIP_IDIOMA', 'es') or 'es').strip() or 'es'
    enviados = 0
    for estudiante in candidatos_inactivos(ahora)[: max(limite_corrida, 0)]:
        if enviados >= limite_corrida:
            break
        if tope_semana and envios_proactivos_semana(estudiante) >= tope_semana:
            continue
        if en_cooldown(estudiante, ahora):
            continue
        nombre_plantilla = plantilla_reenganche(estudiante.pk)
        if ventana_abierta(estudiante, ahora):
            resultado = enviar_meta(
                estudiante.telefono,
                '👋 ¡Te extrañamos! Responde *LISTO* para retomar tu curso.',
                canal_evento='reenganche_inactivos',
                agente_evento=_AGENTE,
            )
        elif nombre_plantilla and puede_recibir_plantilla(estudiante):
            progreso = estudiante.progreso_estudiante.filter(completado=False).first()
            curso_nombre = progreso.curso.nombre if progreso and progreso.curso else 'tu curso'
            resultado = enviar_meta_plantilla(
                estudiante.telefono,
                nombre_plantilla,
                {
                    '1': estudiante.nombre or 'estudiante',
                    '2': curso_nombre,
                },
                idioma=idioma,
            )
        else:
            continue
        if isinstance(resultado, dict) and resultado.get('success'):
            enviados += 1
    logger.info('reenganche_inactivos enviados=%s', enviados)
    return enviados