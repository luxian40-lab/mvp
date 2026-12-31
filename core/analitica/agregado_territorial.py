"""Agregados territoriales k-anonimizados (calibración IQ Rural v0).

No calcula índice ni pesos. Ver ``docs/CONTRATO_SENALES_IQ_RURAL_EKI.md``.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

# Prefijos de event_type / señal → dimensión v0 (sin pesos).
_PREFIJOS_DIMENSION: dict[str, tuple[str, ...]] = {
    'actividad_formativa': ('forma.', 'curso.', 'progreso.', 'certificado.'),
    'retencion': ('retencion.', 'abandono.', 'persistencia.'),
    'salud_entrega': ('entrega.', 'wa.', 'canal.', 'mensaje.'),
}

_CAMPOS_SALIDA_PROHIBIDOS = frozenset(
    {'telefono', 'nombre', 'cedula', 'email', 'actor_id', 'estudiante', 'payload'}
)


def iq_rural_k() -> int:
    try:
        return max(1, int(getattr(settings, 'EKI_IQ_RURAL_K', 10) or 10))
    except (TypeError, ValueError):
        return 10


def agregados_habilitados() -> bool:
    return bool(getattr(settings, 'EKI_IQ_RURAL_AGREGADOS_ENABLED', False))


def _normalizar_territory_id(territory_id: str) -> str:
    tid = (territory_id or '').strip()
    if not tid:
        raise ValueError('territory_id requerido')
    return tid[:32]


def _prefijo_departamento(municipio_tid: str) -> str:
    """Prefijo DIVIPOLA de departamento (2 dígitos) desde código municipal."""
    m = (municipio_tid or '').strip()
    if len(m) >= 2 and m[:2].isdigit():
        return m[:2]
    return ''


def _filtro_municipio(territory_id: str) -> Q:
    return Q(territory_id=territory_id)


def _filtro_departamento(depto_prefix: str) -> Q:
    if not depto_prefix:
        return Q(pk__in=[])
    return Q(territory_id__regex=rf'^{depto_prefix}\d{{3}}$')


def _clasificar_tipo(tipo: str) -> str | None:
    t = (tipo or '').lower()
    for dimension, prefijos in _PREFIJOS_DIMENSION.items():
        if any(t.startswith(p) for p in prefijos):
            return dimension
    return None


def _clasificar_event_type(event_type: str) -> str | None:
    return _clasificar_tipo(event_type)


def _conteos_senales(qs, k: int) -> dict[str, int]:
    total = qs.count()
    por_dimension: dict[str, int] = {d: 0 for d in _PREFIJOS_DIMENSION}
    por_dimension['densidad_senales'] = total
    for row in qs.values('tipo').annotate(n=Count('id')):
        dim = _clasificar_tipo(row['tipo'])
        if dim:
            por_dimension[dim] = por_dimension.get(dim, 0) + row['n']
    return {'total_hechos': total, 'dimensiones_v0': por_dimension}


def _conteos_outbox(qs) -> dict[str, int]:
    extra: dict[str, int] = {d: 0 for d in _PREFIJOS_DIMENSION}
    extra_total = 0
    for row in qs.values('event_type').annotate(n=Count('id')):
        extra_total += row['n']
        dim = _clasificar_event_type(row['event_type'])
        if dim:
            extra[dim] = extra.get(dim, 0) + row['n']
    return {'outbox_total': extra_total, 'outbox_dimensiones': extra}


def _fusionar_conteos(senales: dict, outbox: dict) -> dict[str, int]:
    dims = dict(senales.get('dimensiones_v0') or {})
    for d, n in (outbox.get('outbox_dimensiones') or {}).items():
        dims[d] = dims.get(d, 0) + n
    total = int(senales.get('total_hechos') or 0) + int(outbox.get('outbox_total') or 0)
    dims['densidad_senales'] = int(senales.get('dimensiones_v0', {}).get('densidad_senales') or 0)
    dims['total_agregado'] = total
    return dims


def _contar_en_nivel(
    *,
    filtro_territorio: Q,
    since,
    org_id: int | None,
) -> dict[str, Any]:
    from core.models import EventOutbox, SenalTerritorial

    qs_senal = SenalTerritorial.objects.filter(filtro_territorio, occurred_at__gte=since)
    qs_outbox = EventOutbox.objects.filter(
        filtro_territorio,
        occurred_at__gte=since,
    ).exclude(territory_id='')
    if org_id is not None:
        qs_senal = qs_senal.filter(org_id=org_id)
        qs_outbox = qs_outbox.filter(org_id=org_id)

    from core.analitica.personas_territorio import contar_personas_activo, conteo_por_persona

    if contar_personas_activo():
        return conteo_por_persona(
            qs_senal, qs_outbox, _clasificar_tipo, tuple(_PREFIJOS_DIMENSION), iq_rural_k(),
        )
    senales = _conteos_senales(qs_senal, iq_rural_k())
    outbox = _conteos_outbox(qs_outbox)
    dimensiones = _fusionar_conteos(senales, outbox)
    n = int(dimensiones.get('total_agregado') or 0)
    return {'n': n, 'dimensiones_v0': dimensiones}


def _suprimir_resta(n_a: int, n_b: int, k: int) -> int | None:
    resto = abs(int(n_a) - int(n_b))
    if resto < k:
        return None
    return resto


def _sanitizar_salida(data: dict) -> dict:
    """Elimina claves de PII si aparecieran en extensiones futuras."""
    return {k: v for k, v in data.items() if k not in _CAMPOS_SALIDA_PROHIBIDOS}


def agregar_hechos_territorio(
    territory_id: str,
    *,
    ventana_horas: int,
    org_id: int | None = None,
) -> dict[str, Any]:
    """
    Cuenta señales y hechos outbox en ventana, con k-anonimato y posible roll-up a depto.
    No escribe auditoría; no comprueba feature flag.
    """
    k = iq_rural_k()
    tid_mun = _normalizar_territory_id(territory_id)
    ventana = max(1, int(ventana_horas))
    since = timezone.now() - timedelta(hours=ventana)
    depto = _prefijo_departamento(tid_mun)

    mun = _contar_en_nivel(
        filtro_territorio=_filtro_municipio(tid_mun),
        since=since,
        org_id=org_id,
    )
    nivel = 'municipio'
    tid_agregado = tid_mun
    conteo = mun

    if mun['n'] < k and depto:
        dep = _contar_en_nivel(
            filtro_territorio=_filtro_departamento(depto),
            since=since,
            org_id=org_id,
        )
        if dep['n'] >= k:
            nivel = 'departamento'
            tid_agregado = depto
            conteo = dep
        elif dep['n'] < k:
            return {
                'estado': 'cobertura_insuficiente',
                'k': k,
                'territory_id_solicitado': tid_mun,
                'nivel_intentado': 'departamento',
                'ventana_horas': ventana,
            }
    elif mun['n'] < k:
        return {
            'estado': 'cobertura_insuficiente',
            'k': k,
            'territory_id_solicitado': tid_mun,
            'nivel_intentado': 'municipio',
            'ventana_horas': ventana,
        }

    return _sanitizar_salida(
        {
            'estado': 'ok',
            'k': k,
            'territory_id_solicitado': tid_mun,
            'territory_id_agregado': tid_agregado,
            'nivel': nivel,
            'ventana_horas': ventana,
            'n': conteo['n'],
            'dimensiones_v0': conteo['dimensiones_v0'],
        }
    )


def consultar_agregado_territorial(
    territory_id: str,
    *,
    ventana_horas: int,
    usuario=None,
    admin_ident: str = '',
    org_id: int | None = None,
    org_id_comparacion: int | None = None,
    ventana_horas_comparacion: int | None = None,
) -> dict[str, Any]:
    """
    Consulta agregado con flag, supresión por resta y auditoría.
    """
    if not agregados_habilitados():
        return {'estado': 'deshabilitado'}

    base = agregar_hechos_territorio(
        territory_id,
        ventana_horas=ventana_horas,
        org_id=org_id,
    )

    k = iq_rural_k()
    tid_mun = _normalizar_territory_id(territory_id)

    comparaciones: dict[str, Any] = {}
    if base.get('estado') == 'ok':
        n_base = int(base.get('n') or 0)

        if ventana_horas_comparacion is not None:
            otro = agregar_hechos_territorio(
                territory_id,
                ventana_horas=int(ventana_horas_comparacion),
                org_id=org_id,
            )
            if otro.get('estado') == 'ok':
                diff = _suprimir_resta(n_base, int(otro.get('n') or 0), k)
                if diff is not None:
                    comparaciones['diferencia_ventanas'] = {
                        'ventana_a_horas': ventana_horas,
                        'ventana_b_horas': int(ventana_horas_comparacion),
                        'diferencia_absoluta': diff,
                    }

        if org_id is not None and org_id_comparacion is not None:
            org_b = agregar_hechos_territorio(
                territory_id,
                ventana_horas=ventana_horas,
                org_id=org_id_comparacion,
            )
            if org_b.get('estado') == 'ok':
                diff_org = _suprimir_resta(n_base, int(org_b.get('n') or 0), k)
                if diff_org is not None:
                    comparaciones['diferencia_orgs'] = {
                        'org_a': org_id,
                        'org_b': org_id_comparacion,
                        'diferencia_absoluta': diff_org,
                    }

    if comparaciones and base.get('estado') == 'ok':
        base = dict(base)
        base['comparaciones'] = comparaciones

    _registrar_auditoria_consulta(
        usuario=usuario,
        admin_ident=admin_ident,
        territory_id_solicitado=tid_mun,
        resultado=base,
        ventana_horas=ventana_horas,
    )
    return base


def _registrar_auditoria_consulta(
    *,
    usuario,
    admin_ident: str,
    territory_id_solicitado: str,
    resultado: dict,
    ventana_horas: int,
) -> None:
    from core.analitica.models_iq_rural_audit import ConsultaAgregadoTerritorial

    ConsultaAgregadoTerritorial.objects.create(
        usuario=usuario if getattr(usuario, 'pk', None) else None,
        admin_ident=(admin_ident or '')[:64],
        territory_id_solicitado=territory_id_solicitado[:32],
        territory_id_agregado=(resultado.get('territory_id_agregado') or '')[:32],
        nivel=(resultado.get('nivel') or resultado.get('nivel_intentado') or '')[:20],
        ventana_horas=max(0, int(ventana_horas)),
        estado_resultado=(resultado.get('estado') or 'desconocido')[:40],
    )