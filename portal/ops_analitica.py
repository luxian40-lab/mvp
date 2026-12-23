"""Portfolio y glance de Analítica ops (admin).

Vive en portal para no romper el freno core→portal.
Reutiliza universo y fórmulas del portal; no inventa denominadores.
"""
from __future__ import annotations

import json
from datetime import timedelta

from django.utils import timezone
from django.utils.html import format_html

from core.analitica.nps_cierre import nps_nota_cierre
from core.analitica.ops_contrato import METRICAS_OPS, claves_glance
from core.models import Cliente, ProgresoEstudiante, WhatsappLog
from portal.analitica_universo import ids_estudiantes_analitica
from portal.cobertura_geo import resumen_cobertura_geografica
from portal.metricas_curso import metricas_cursos
from portal.uso_plataforma import uso_plataforma


def _semaforo(inicio_pct, culminacion_pct, abandono_pct, nps) -> str:
    """verde / amarillo / rojo según inputs del glance (heurística ops)."""
    malos = 0
    if inicio_pct is not None and inicio_pct < 40:
        malos += 1
    if culminacion_pct is not None and culminacion_pct < 25:
        malos += 1
    if abandono_pct is not None and abandono_pct > 40:
        malos += 1
    if nps is not None and nps < 0:
        malos += 1
    if malos >= 2:
        return 'rojo'
    if malos == 1:
        return 'amarillo'
    return 'verde'


def _fmt_pct(value) -> str:
    if value is None:
        return '—'
    return f'{value:.1f}%'


def _fmt_nps(value) -> str:
    if value is None:
        return '—'
    prefix = '+' if value > 0 else ''
    return f'{prefix}{value}'


def _celda_semaforo(estado: str):
    return format_html(
        '<span class="ops-sem ops-sem--{}" aria-hidden="true"></span>{}',
        estado,
        estado,
    )


def _serie_chart_unfold(serie_chart: dict) -> tuple[str, str]:
    labels = list(serie_chart.get('labels') or [])
    values = list(serie_chart.get('values') or [])
    if not labels:
        return '', ''
    chart_data = json.dumps({
        'labels': labels,
        'datasets': [{
            'label': 'Activos por mes',
            'data': values,
            'backgroundColor': 'var(--color-primary-500)',
            'borderColor': 'var(--color-primary-600)',
            'borderWidth': 0,
        }],
    })
    chart_options = json.dumps({
        'maintainAspectRatio': False,
        'scales': {
            'x': {'stacked': False},
            'y': {'beginAtZero': True},
        },
        'plugins': {'legend': {'display': False}},
    })
    return chart_data, chart_options


def _portfolio_tabla(filas: list[dict], labels: dict[str, str]) -> dict:
    ns = labels['activos_7d']
    headers = [
        'Organización',
        f'{ns} · NS',
        labels['inicio_pct'],
        labels['culminacion_iniciados_pct'],
        labels['abandono_2s_pct'],
        labels['nps'],
        'Señal',
    ]
    rows = []
    for f in filas:
        org = format_html(
            '<a href="{}">{}</a>',
            f['glance_url'],
            f['nombre'],
        )
        rows.append({
            'cols': [
                org,
                str(f['activos_7d']),
                _fmt_pct(f['inicio_pct']),
                _fmt_pct(f['culminacion_iniciados_pct']),
                _fmt_pct(f['abandono_2s_pct']),
                _fmt_nps(f['nps']),
                _celda_semaforo(f['semaforo']),
            ],
        })
    return {'headers': headers, 'rows': rows}


def activos_7d(org, grupo_id: int | None = None) -> int:
    """North Star: avance o mensaje INCOMING en 7 días (universo analitica)."""
    ids = ids_estudiantes_analitica(org, grupo_id)
    if not ids:
        return 0
    ahora = timezone.now()
    hace = ahora - timedelta(days=7)
    avance = set(
        ProgresoEstudiante.objects.filter(
            estudiante_id__in=ids,
            fecha_ultimo_avance__gte=hace,
        ).values_list('estudiante_id', flat=True)
    )
    escritos = set(
        WhatsappLog.objects.filter(
            estudiante_id__in=ids,
            tipo='INCOMING',
            fecha__gte=hace,
        ).values_list('estudiante_id', flat=True)
    )
    escritos.discard(None)
    return len(avance | escritos)


def glance_cliente(org, grupo_id: int | None = None) -> dict:
    """Capa 2: 5 KPIs + serie activos + link a Centro de Éxito."""
    uso = uso_plataforma(org, grupo_id=grupo_id)
    cursos = metricas_cursos(org, grupo_id=grupo_id)
    total = cursos['total']
    ids = ids_estudiantes_analitica(org, grupo_id) if grupo_id else None
    nps = nps_nota_cierre(cliente_id=org.pk, estudiante_ids=ids)
    a7 = activos_7d(org, grupo_id=grupo_id)
    inicio = total.get('inicio_pct')
    culminacion = total.get('culminacion_iniciados_pct')
    abandono = uso.get('abandono_2s_pct')
    nps_val = nps.get('nps')
    registrados = int(total.get('registrados') or uso.get('registrados') or 0)
    iniciaron_reg = int(total.get('iniciaron_reg') or 0)
    kpis = {
        'activos_7d': a7,
        'inicio_pct': inicio,
        'culminacion_iniciados_pct': culminacion,
        'abandono_2s_pct': abandono,
        'nps': nps_val,
        'nps_n': nps.get('n') or 0,
        'registrados': registrados,
        'iniciaron_reg': iniciaron_reg,
        'iniciaron': int(total.get('iniciaron') or 0),
        'terminaron': int(total.get('terminaron') or 0),
        'abandono_2s_n': int(uso.get('abandono_2s_n') or 0),
        'abandono_2s_base': int(uso.get('abandono_2s_base') or 0),
        'en_curso': uso.get('en_curso') or 0,
        'certificados': uso.get('certificados') or 0,
    }
    serie = uso.get('serie_activos') or []
    serie_chart = {
        'labels': [b.get('etiqueta', '') for b in serie],
        'values': [b.get('valor', 0) for b in serie],
    }
    chart_data, chart_options = _serie_chart_unfold(serie_chart)
    cob = resumen_cobertura_geografica(
        org, None, include_por_curso=False, include_puntos=False, grupo_id=grupo_id,
    )
    cobertura = {
        'total_estudiantes': cob['total_estudiantes'],
        'departamentos_distintos': cob['departamentos_distintos'],
        'municipios_distintos': cob['municipios_distintos'],
        'con_municipio_mapeado': cob['con_municipio_mapeado'],
        'top_municipios': cob['top_municipios'],
        'marcadores_municipio': cob['marcadores_municipio'],
        'por_departamento': [
            {'departamento': d['departamento'], 'cantidad': d['cantidad']}
            for d in cob['por_departamento'][:8]
        ],
    }
    return {
        'org': org,
        'org_id': org.pk,
        'org_nombre': org.nombre,
        'kpis': kpis,
        'orden_kpis': claves_glance(),
        'labels': {k: METRICAS_OPS[k]['label'] for k in claves_glance()},
        'serie_activos': serie,
        'serie_chart': serie_chart,
        'chart_data': chart_data,
        'chart_options': chart_options,
        'semaforo': _semaforo(inicio, culminacion, abandono, nps_val),
        'ce_url': f'/admin/dashboard/?tab=retencion&cliente={org.pk}',
        'cursos_lineas': cursos.get('lineas') or [],
        'cobertura': cobertura,
    }


def portfolio_clientes(*, limite: int = 50) -> dict:
    """Capa 1: ranking de orgs activas por activos_7d (desc), luego nombre."""
    orgs = list(
        Cliente.objects.filter(activo=True).order_by('nombre')[: max(limite * 3, 80)]
    )
    filas = []
    for org in orgs:
        g = glance_cliente(org)
        k = g['kpis']
        filas.append({
            'org_id': org.pk,
            'nombre': org.nombre,
            'activos_7d': k['activos_7d'],
            'inicio_pct': k['inicio_pct'],
            'culminacion_iniciados_pct': k['culminacion_iniciados_pct'],
            'abandono_2s_pct': k['abandono_2s_pct'],
            'nps': k['nps'],
            'nps_n': k['nps_n'],
            'registrados': k['registrados'],
            'semaforo': g['semaforo'],
            'glance_url': f'/admin/dashboard/?tab=portfolio&cliente={org.pk}&cargar=1',
            'ce_url': g['ce_url'],
        })
    filas.sort(
        key=lambda f: (-(f['activos_7d'] or 0), (f['nombre'] or '').casefold()),
    )
    filas = filas[:limite]
    labels = {k: METRICAS_OPS[k]['label'] for k in claves_glance()}
    return {
        'filas': filas,
        'n': len(filas),
        'orden_kpis': claves_glance(),
        'labels': labels,
        'north_star': METRICAS_OPS['activos_7d']['label'],
        'portfolio_tabla': _portfolio_tabla(filas, labels),
    }