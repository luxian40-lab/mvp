"""Quiénes están detrás de una caja de Analítica.

Sin curso, grupo ni fecha, el conteo es el de la caja.
Con recorte, la lista es solo de ese curso, grupo o inscripción.
"""
from __future__ import annotations

from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.utils import timezone

from core.models import Estudiante, ProgresoEstudiante
from portal.analitica_universo import ids_estudiantes_analitica
from portal.retencion_service import _parse_fecha
from portal.uso_plataforma import (
    _ids_actividad,
    _ids_con_avance,
    _ids_en_curso,
    _meses_atras,
    _rango_mes,
)

POR_PAGINA = 50

SEGMENTOS = {
    'inicio': {
        'titulo': 'Quienes iniciaron',
        'caja': 'Tasa de inicio',
        'definicion': (
            'Registrados que iniciaron al menos un curso: '
            'fecha de avance, módulo cerrado o curso terminado.'
        ),
    },
    'no_inicio': {
        'titulo': 'Quienes no iniciaron',
        'caja': 'Tasa de no inicio',
        'definicion': 'Registrados sin fecha de avance en ningún curso.',
    },
    'en_curso': {
        'titulo': 'Quienes van en curso',
        'caja': 'En curso (avance real)',
        'definicion': 'Iniciaron un curso y aún no lo terminan.',
    },
    'culminaron': {
        'titulo': 'Quienes culminaron',
        'caja': 'Culminación',
        'definicion': 'Registrados que completaron al menos un curso.',
    },
    'segundo': {
        'titulo': 'Quienes iniciaron un segundo curso',
        'caja': 'Inicio de segundo curso',
        'definicion': 'Iniciaron al menos dos cursos.',
    },
    'abandono_2s': {
        'titulo': 'Quienes no avanzan hace 2 semanas',
        'caja': 'Tasa de abandono 2 semanas',
        'definicion': 'Van en curso y no avanzaron ni escribieron en 14 días.',
    },
    'activos_mes': {
        'titulo': 'Activos este mes',
        'caja': 'Activos este mes',
        'definicion': 'Van en curso y este mes avanzaron o escribieron.',
    },
    'retorno': {
        'titulo': 'Quienes volvieron',
        'caja': 'Tasa de retorno',
        'definicion': 'Ya tenían actividad hace más de 30 días y volvieron en los últimos 30.',
    },
    'uso': {
        'titulo': 'Quienes usaron el producto este mes',
        'caja': 'Uso del producto',
        'definicion': 'Registrados que este mes avanzaron o escribieron.',
    },
}

_INICIO = (
    Q(completado=True)
    | Q(fecha_ultimo_avance__isnull=False)
    | Q(modulos_completados__isnull=False)
)


def _ids_iniciaron(ids) -> set[int]:
    if not ids:
        return set()
    return set(
        ProgresoEstudiante.objects.filter(estudiante_id__in=ids)
        .filter(_INICIO)
        .values_list('estudiante_id', flat=True)
        .distinct()
    )


def _ids_completaron(ids) -> set[int]:
    if not ids:
        return set()
    return set(
        ProgresoEstudiante.objects.filter(estudiante_id__in=ids, completado=True)
        .values_list('estudiante_id', flat=True)
        .distinct()
    )


def _ids_segundo(ids) -> set[int]:
    if not ids:
        return set()
    filas = (
        ProgresoEstudiante.objects.filter(estudiante_id__in=ids)
        .filter(_INICIO)
        .values('estudiante_id')
        .annotate(n=Count('curso_id', distinct=True))
        .filter(n__gte=2)
    )
    return {fila['estudiante_id'] for fila in filas}


def _mes_actual():
    anio, mes = _meses_atras(6)[-1]
    return _rango_mes(anio, mes)


def ids_segmento_caja(org, segmento: str, universo: set[int] | None = None) -> set[int]:
    """Conjunto de la caja, sin recorte de curso ni fecha."""
    if segmento not in SEGMENTOS:
        return set()
    if universo is None:
        universo = ids_estudiantes_analitica(org)
    if segmento == 'inicio':
        return _ids_iniciaron(universo)
    if segmento == 'no_inicio':
        return set(universo) - _ids_con_avance(org, universo)
    if segmento == 'culminaron':
        return _ids_completaron(universo)
    if segmento == 'segundo':
        return _ids_segundo(universo)
    if segmento == 'en_curso':
        return _ids_en_curso(universo, org)
    ahora = timezone.now()
    if segmento == 'abandono_2s':
        en_curso = _ids_en_curso(universo, org)
        actividad = _ids_actividad(
            org, ahora - timedelta(days=14), ahora + timedelta(seconds=1), universo,
        )
        return en_curso - actividad
    if segmento == 'activos_mes':
        inicio, fin = _mes_actual()
        return _ids_actividad(org, inicio, fin, universo) & _ids_en_curso(universo, org)
    if segmento == 'retorno':
        hace_30 = ahora - timedelta(days=30)
        cohorte = _ids_actividad(
            org, ahora - timedelta(days=3650), hace_30, universo,
        ) & _ids_con_avance(org, universo)
        recientes = _ids_actividad(org, hace_30, ahora + timedelta(seconds=1), universo)
        return cohorte & recientes
    if segmento == 'uso':
        inicio, fin = _mes_actual()
        return _ids_actividad(org, inicio, fin, universo)
    return set()


def _universo(org, grupo_id) -> set[int]:
    ids = ids_estudiantes_analitica(org)
    if not grupo_id or not ids:
        return ids
    return set(
        Estudiante.objects.filter(id__in=ids, grupos__id=grupo_id)
        .values_list('id', flat=True)
    )


def _ids_recorte(org, segmento, universo, *, curso_id, desde, hasta) -> set[int]:
    """Personas con una inscripción en el curso o en las fechas pedidas."""
    qs = ProgresoEstudiante.objects.filter(estudiante_id__in=universo)
    if curso_id:
        qs = qs.filter(curso_id=curso_id)
    if desde:
        qs = qs.filter(fecha_inicio__date__gte=desde)
    if hasta:
        qs = qs.filter(fecha_inicio__date__lte=hasta)
    inscritos = set(qs.values_list('estudiante_id', flat=True))
    if not inscritos:
        return set()
    if segmento == 'inicio':
        return set(qs.filter(_INICIO).values_list('estudiante_id', flat=True))
    if segmento == 'no_inicio':
        empezaron = set(qs.filter(_INICIO).values_list('estudiante_id', flat=True))
        return inscritos - empezaron
    if segmento == 'culminaron':
        return set(qs.filter(completado=True).values_list('estudiante_id', flat=True))
    if segmento == 'segundo':
        filas = (
            qs.filter(_INICIO)
            .values('estudiante_id')
            .annotate(n=Count('curso_id', distinct=True))
            .filter(n__gte=2)
        )
        return {fila['estudiante_id'] for fila in filas}
    if segmento == 'en_curso':
        return set(
            qs.filter(completado=False)
            .filter(Q(fecha_ultimo_avance__isnull=False) | Q(modulos_completados__isnull=False))
            .values_list('estudiante_id', flat=True)
        )
    ahora = timezone.now()
    if segmento == 'abandono_2s':
        en_curso = _ids_recorte(
            org, 'en_curso', universo, curso_id=curso_id, desde=desde, hasta=hasta,
        )
        actividad = _ids_actividad(
            org, ahora - timedelta(days=14), ahora + timedelta(seconds=1), inscritos,
        )
        return en_curso - actividad
    if segmento == 'activos_mes':
        en_curso = _ids_recorte(
            org, 'en_curso', universo, curso_id=curso_id, desde=desde, hasta=hasta,
        )
        inicio, fin = _mes_actual()
        return _ids_actividad(org, inicio, fin, inscritos) & en_curso
    if segmento == 'retorno':
        hace_30 = ahora - timedelta(days=30)
        cohorte = _ids_actividad(
            org, ahora - timedelta(days=3650), hace_30, inscritos,
        ) & _ids_iniciaron(inscritos)
        recientes = _ids_actividad(org, hace_30, ahora + timedelta(seconds=1), inscritos)
        return cohorte & recientes
    if segmento == 'uso':
        inicio, fin = _mes_actual()
        return _ids_actividad(org, inicio, fin, inscritos)
    return set()


def personas_segmento(
    org,
    segmento: str,
    *,
    curso_id=None,
    grupo_id=None,
    desde=None,
    hasta=None,
    q='',
    page=1,
) -> dict:
    meta = SEGMENTOS.get(segmento)
    if meta is None:
        return {
            'segmento': '',
            'titulo': 'Lista',
            'caja': '',
            'definicion': '',
            'filas': [],
            'pagina': None,
            'q': '',
            'total': 0,
            'recorte': False,
            'valido': False,
        }
    desde_d = _parse_fecha(desde)
    hasta_d = _parse_fecha(hasta)
    universo = _universo(org, grupo_id)
    recorte_inscripcion = bool(curso_id or desde_d or hasta_d)
    if recorte_inscripcion:
        ids = _ids_recorte(
            org, segmento, universo, curso_id=curso_id, desde=desde_d, hasta=hasta_d,
        )
    elif grupo_id:
        ids = ids_segmento_caja(org, segmento, universo)
    else:
        ids = ids_segmento_caja(org, segmento, universo)
    texto = (q or '').strip()
    qs = Estudiante.objects.filter(id__in=ids, cliente=org).order_by('nombre', 'id')
    if texto:
        qs = qs.filter(nombre__icontains=texto)
    paginator = Paginator(qs, POR_PAGINA)
    pagina = paginator.get_page(page)
    page_ids = [est.id for est in pagina.object_list]
    cursos_de: dict[int, list[str]] = {}
    ultimo: dict[int, object] = {}
    if page_ids:
        progresos = ProgresoEstudiante.objects.filter(
            estudiante_id__in=page_ids,
            estudiante__cliente=org,
        ).select_related('curso')
        if curso_id:
            progresos = progresos.filter(curso_id=curso_id)
        for progreso in progresos:
            cursos_de.setdefault(progreso.estudiante_id, [])
            nombre = progreso.curso.nombre if progreso.curso_id else ''
            if nombre and nombre not in cursos_de[progreso.estudiante_id]:
                cursos_de[progreso.estudiante_id].append(nombre)
            ts = progreso.fecha_ultimo_avance
            if ts and (progreso.estudiante_id not in ultimo or ts > ultimo[progreso.estudiante_id]):
                ultimo[progreso.estudiante_id] = ts
    filas = []
    for est in pagina.object_list:
        filas.append({
            'estudiante_id': est.id,
            'nombre': est.nombre,
            'cursos': ', '.join(cursos_de.get(est.id) or []) or '—',
            'ultimo': ultimo.get(est.id),
        })
    return {
        'segmento': segmento,
        'titulo': meta['titulo'],
        'caja': meta['caja'],
        'definicion': meta['definicion'],
        'filas': filas,
        'pagina': pagina,
        'q': texto,
        'total': paginator.count,
        'recorte': bool(curso_id or grupo_id or desde_d or hasta_d),
        'valido': True,
    }
