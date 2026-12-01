"""
Cálculo idempotente de ResumenDiarioCurso (P7 slice 1).

Definiciones (guía §11.9 / portal retención donde aplica):
- inscritos: ProgresoEstudiante con fecha_inicio <= fin del día.
- onboarding: inscritos que hoy no están en ESTADOS_SIN_ONBOARDING (hueco: estado_chat no es histórico).
- empezaron: inscritos con al menos un MóduloCompletado o fecha_ultimo_avance <= fin del día.
- activos_Nd: inscritos no completados con última actividad (avance o WA entrante) en los N días previos al cierre del día.
- listos_dia: eventos telemetría listo_recibido ese día (curso o estudiante del curso).
- mensajes_*: WhatsappLog del día de estudiantes inscritos al cierre.
- completados_por_modulo: conteos por modulo_id de ModuloCompletado ese día.
- certificados: emitidos ese día (fecha_emision) para el curso.
- fallos_wa_por_codigo: SENT con fallo ese día (estado o error_codigo).
- media_fallida: eventos media_fallida ese día.
- llm_costo_usd: suma UsoLLM del cliente ese día (hueco: sin curso_id en UsoLLM → 0 en filas por curso).
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import Count, Q
from django.utils import timezone

from core.analitica.models_resumen_diario import ResumenDiarioCurso

# Misma lista que portal.retencion_service (evitar import portal desde core).
_ESTADOS_SIN_ONBOARDING = frozenset({
    'ESPERANDO_HABEAS_DATA',
    'ESPERANDO_CEDULA',
    'CONFIRMANDO_DATOS',
    'ESPERANDO_AYUDA_MODIFICAR',
    'ESPERANDO_CORRECCION_DATOS',
    'nuevo',
    'esperando_tipo_doc',
    'esperando_cedula_legacy',
    'esperando_nombre',
})

def _rango_dia(fecha: date) -> tuple[timezone.datetime, timezone.datetime]:
    tz = timezone.get_current_timezone()
    inicio = timezone.make_aware(datetime.combine(fecha, time.min), tz)
    return inicio, inicio + timedelta(days=1)


def _progreso_inscritos_al_cierre(cliente_id: int, curso_id: int, fin_exclusive: timezone.datetime):
    from core.models import ProgresoEstudiante

    return ProgresoEstudiante.objects.filter(
        estudiante__cliente_id=cliente_id,
        curso_id=curso_id,
        fecha_inicio__lt=fin_exclusive,
    )


def _conteo_onboarding(progreso_qs) -> int:
    return progreso_qs.exclude(estudiante__estado_chat__in=_ESTADOS_SIN_ONBOARDING).count()


def _conteo_empezaron(progreso_qs, fin_exclusive: timezone.datetime) -> int:
    from core.models import ModuloCompletado

    ids = set(progreso_qs.values_list('id', flat=True))
    if not ids:
        return 0
    con_mod = set(
        ModuloCompletado.objects.filter(
            progreso_id__in=ids,
            fecha_completado__lt=fin_exclusive,
        ).values_list('progreso_id', flat=True)
        .distinct()
    )
    con_avance = set(
        progreso_qs.filter(
            fecha_ultimo_avance__isnull=False,
            fecha_ultimo_avance__lt=fin_exclusive,
        ).values_list('id', flat=True)
    )
    return len(con_mod | con_avance)


def _ultima_wa_entrante_hasta(estudiante_ids: set[int], fin_exclusive: timezone.datetime) -> dict[int, timezone.datetime]:
    from core.models import WhatsappLog

    if not estudiante_ids:
        return {}
    from django.db.models import Max

    agg = (
        WhatsappLog.objects.filter(
            estudiante_id__in=estudiante_ids,
            tipo='INCOMING',
            fecha__lt=fin_exclusive,
        )
        .values('estudiante_id')
        .annotate(ultima=Max('fecha'))
    )
    return {row['estudiante_id']: row['ultima'] for row in agg if row['ultima']}


def _conteo_activos(progreso_qs, fin_exclusive: timezone.datetime, dias: int) -> int:
    umbral = fin_exclusive - timedelta(days=max(1, dias))
    no_completados = progreso_qs.filter(completado=False)
    est_ids = set(no_completados.values_list('estudiante_id', flat=True))
    wa_map = _ultima_wa_entrante_hasta(est_ids, fin_exclusive)
    activos = 0
    for row in no_completados.values('estudiante_id', 'fecha_ultimo_avance'):
        ult = row['fecha_ultimo_avance']
        wa = wa_map.get(row['estudiante_id'])
        if wa and (ult is None or wa > ult):
            ult = wa
        if ult and ult >= umbral and ult < fin_exclusive:
            activos += 1
    return activos


def _conteo_listos_dia(
    cliente_id: int,
    curso_id: int,
    est_ids: set[int],
    inicio: timezone.datetime,
    fin_exclusive: timezone.datetime,
) -> int:
    from core.models import EstudianteEventoAprendizaje

    qs = EstudianteEventoAprendizaje.objects.filter(
        cliente_id=cliente_id,
        tipo=EstudianteEventoAprendizaje.TIPO_LISTO_RECIBIDO,
        created_at__gte=inicio,
        created_at__lt=fin_exclusive,
    ).filter(Q(curso_id=curso_id) | Q(curso__isnull=True, estudiante_id__in=est_ids))
    return qs.count()


def _conteo_mensajes(est_ids: set[int], inicio: timezone.datetime, fin_exclusive: timezone.datetime) -> tuple[int, int]:
    from core.models import WhatsappLog

    if not est_ids:
        return 0, 0
    base = WhatsappLog.objects.filter(
        estudiante_id__in=est_ids,
        fecha__gte=inicio,
        fecha__lt=fin_exclusive,
    )
    entrantes = base.filter(tipo='INCOMING').count()
    salientes = base.filter(tipo='SENT').count()
    return entrantes, salientes


def _completados_por_modulo(
    progreso_ids: set[int],
    inicio: timezone.datetime,
    fin_exclusive: timezone.datetime,
) -> dict[str, int]:
    from core.models import ModuloCompletado

    if not progreso_ids:
        return {}
    rows = (
        ModuloCompletado.objects.filter(
            progreso_id__in=progreso_ids,
            fecha_completado__gte=inicio,
            fecha_completado__lt=fin_exclusive,
        )
        .values('modulo_id')
        .annotate(n=Count('id'))
    )
    return {str(row['modulo_id']): row['n'] for row in rows}


def _conteo_certificados_dia(
    cliente_id: int,
    curso_id: int,
    inicio: timezone.datetime,
    fin_exclusive: timezone.datetime,
) -> int:
    from core.certificados.models_certificados import Certificado

    return Certificado.objects.filter(
        estudiante__cliente_id=cliente_id,
        curso_id=curso_id,
        emitido=True,
        fecha_emision__gte=inicio,
        fecha_emision__lt=fin_exclusive,
    ).count()


def _fallos_wa_por_codigo(
    est_ids: set[int],
    inicio: timezone.datetime,
    fin_exclusive: timezone.datetime,
) -> dict[str, int]:
    from core.models import WhatsappLog

    if not est_ids:
        return {}
    qs = WhatsappLog.objects.filter(
        estudiante_id__in=est_ids,
        tipo='SENT',
        fecha__gte=inicio,
        fecha__lt=fin_exclusive,
    ).filter(
        Q(estado__iexact='failed')
        | Q(estado__iexact='undelivered')
        | Q(estado__iexact='error')
        | ~Q(error_codigo='')
    )
    counter: Counter[str] = Counter()
    for row in qs.values_list('error_codigo', 'estado'):
        codigo = (row[0] or row[1] or 'sin_codigo').strip() or 'sin_codigo'
        counter[str(codigo)[:32]] += 1
    return dict(counter)


def _conteo_media_fallida(
    cliente_id: int,
    curso_id: int,
    est_ids: set[int],
    inicio: timezone.datetime,
    fin_exclusive: timezone.datetime,
) -> int:
    from core.models import EstudianteEventoAprendizaje

    return EstudianteEventoAprendizaje.objects.filter(
        cliente_id=cliente_id,
        tipo=EstudianteEventoAprendizaje.TIPO_MEDIA_FALLIDA,
        created_at__gte=inicio,
        created_at__lt=fin_exclusive,
    ).filter(Q(curso_id=curso_id) | Q(curso__isnull=True, estudiante_id__in=est_ids)).count()


def _llm_costo_cliente_dia(cliente_id: int, inicio: timezone.datetime, fin_exclusive: timezone.datetime) -> Decimal:
    from django.db.models import Sum

    from core.agentes.models_uso_llm import UsoLLM

    # Hueco: UsoLLM no tiene curso_id; no prorrateamos por curso (queda 0 por fila).
    _ = cliente_id, inicio, fin_exclusive, Sum, UsoLLM
    return Decimal('0')


def calcular_metricas_resumen_diario(cliente_id: int, curso_id: int, fecha: date) -> dict[str, Any]:
    """Métricas para una fila (fecha, cliente, curso). Usado por guardar y verificar."""
    inicio, fin_exclusive = _rango_dia(fecha)
    progreso_qs = _progreso_inscritos_al_cierre(cliente_id, curso_id, fin_exclusive)
    progreso_ids = set(progreso_qs.values_list('id', flat=True))
    est_ids = set(progreso_qs.values_list('estudiante_id', flat=True))

    entrantes, salientes = _conteo_mensajes(est_ids, inicio, fin_exclusive)

    return {
        'inscritos': progreso_qs.count(),
        'onboarding': _conteo_onboarding(progreso_qs),
        'empezaron': _conteo_empezaron(progreso_qs, fin_exclusive),
        'activos_7d': _conteo_activos(progreso_qs, fin_exclusive, 7),
        'activos_30d': _conteo_activos(progreso_qs, fin_exclusive, 30),
        'listos_dia': _conteo_listos_dia(cliente_id, curso_id, est_ids, inicio, fin_exclusive),
        'mensajes_entrantes': entrantes,
        'mensajes_salientes': salientes,
        'completados_por_modulo': _completados_por_modulo(progreso_ids, inicio, fin_exclusive),
        'certificados': _conteo_certificados_dia(cliente_id, curso_id, inicio, fin_exclusive),
        'fallos_wa_por_codigo': _fallos_wa_por_codigo(est_ids, inicio, fin_exclusive),
        'media_fallida': _conteo_media_fallida(cliente_id, curso_id, est_ids, inicio, fin_exclusive),
        'llm_costo_usd': _llm_costo_cliente_dia(cliente_id, inicio, fin_exclusive),
    }


def actualizar_resumen_diario_curso(cliente_id: int, curso_id: int, fecha: date) -> ResumenDiarioCurso:
    """update_or_create idempotente por (fecha, cliente, curso)."""
    metricas = calcular_metricas_resumen_diario(cliente_id, curso_id, fecha)
    obj, _created = ResumenDiarioCurso.objects.update_or_create(
        fecha=fecha,
        cliente_id=cliente_id,
        curso_id=curso_id,
        defaults=metricas,
    )
    return obj


def actualizar_resumen_cliente(cliente_id: int, fecha: date) -> int:
    from core.models import Curso, ProgresoEstudiante

    _, fin_exclusive = _rango_dia(fecha)
    curso_ids = set(
        ProgresoEstudiante.objects.filter(
            estudiante__cliente_id=cliente_id,
            fecha_inicio__lt=fin_exclusive,
        ).values_list('curso_id', flat=True).distinct()
    )
    curso_ids.update(
        ResumenDiarioCurso.objects.filter(cliente_id=cliente_id, fecha=fecha).values_list('curso_id', flat=True)
    )
    n = 0
    for curso_id in curso_ids:
        if calcular_metricas_resumen_diario(cliente_id, curso_id, fecha)['inscritos'] == 0:
            # Sin inscritos al cierre: no hacemos fila vacía salvo que ya existía.
            if not ResumenDiarioCurso.objects.filter(
                fecha=fecha, cliente_id=cliente_id, curso_id=curso_id,
            ).exists():
                continue
        actualizar_resumen_diario_curso(cliente_id, curso_id, fecha)
        n += 1
    return n


def fecha_resumen_ultimo_dia_cerrado() -> date:
    """Día que cierra la corrida de las 03:00 en America/Bogota (ayer local)."""
    return timezone.localdate() - timedelta(days=1)


def comparar_resumen_con_vivo(cliente_id: int, fecha: date) -> list[dict[str, Any]]:
    """Diff entre filas guardadas y cálculo vivo (mismos campos numéricos)."""
    diffs: list[dict[str, Any]] = []
    campos = (
        'inscritos', 'onboarding', 'empezaron', 'activos_7d', 'activos_30d',
        'listos_dia', 'mensajes_entrantes', 'mensajes_salientes', 'certificados',
        'media_fallida', 'llm_costo_usd',
    )
    json_campos = ('completados_por_modulo', 'fallos_wa_por_codigo')
    for row in ResumenDiarioCurso.objects.filter(cliente_id=cliente_id, fecha=fecha):
        vivo = calcular_metricas_resumen_diario(cliente_id, row.curso_id, fecha)
        for c in campos:
            gv = getattr(row, c)
            vv = vivo[c]
            if gv != vv:
                diffs.append({'curso_id': row.curso_id, 'campo': c, 'resumen': gv, 'vivo': vv})
        for c in json_campos:
            gv = getattr(row, c) or {}
            vv = vivo[c] or {}
            if gv != vv:
                diffs.append({'curso_id': row.curso_id, 'campo': c, 'resumen': gv, 'vivo': vv})
    return diffs