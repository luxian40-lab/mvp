"""Hub visual del ecosistema eki para el snapshot del panel Inicio (/admin/)."""
from __future__ import annotations

from typing import Any


def _nodo_status(ok: bool, warn: bool = False) -> str:
    if warn:
        return 'warn'
    return 'ok' if ok else 'empty'


def _build_ecosistema(
    *,
    cursos_activos: int,
    est_activos: int,
    activos_7d: int,
    empresas: int,
    campanas_enviadas: int,
    campanas_7d: int,
    certs: int,
    avance: float,
    eventos_ia: int,
    eventos_ia_total: int,
    sin_progreso: int,
    wa_24h: int = 0,
    wa_fallos_24h: int = 0,
    n_63021: int = 0,
    prospectos: int = 0,
    munis: int = 0,
    twilio_txt: str = '',
) -> dict[str, Any]:
    """
    Hub visual del ecosistema eki (Inicio).

    Regla de producto: Studio NO se conecta a Aprende (productos separados).
    Campo WhatsApp es el ancla operativo. Contadores con etiquetas honestas.
    """
    nodos = [
        {
            'id': 'studio',
            'label': 'Studio',
            'metric_label': 'Vitrina comercial',
            'value': f'{cursos_activos} cursos en admin (proxy, no LMS Studio)',
            'detail': 'Producto aparte · sin cable a Aprende',
            'status': _nodo_status(cursos_activos > 0),
            'url': 'https://studio.eki.technology/studio/',
            'external': True,
            'icon': 'palette',
            'x': 8,
            'y': 14,
            'z': 8,
            'island': True,
        },
        {
            'id': 'aprende',
            'label': 'Aprende',
            'metric_label': 'Aula LMS',
            'value': (
                f'{est_activos} estudiantes con ficha'
                if est_activos
                else 'Sin fichas aún'
            ),
            'detail': 'Producto aparte · entra por aprende.eki',
            'status': 'ok',
            'url': 'https://aprende.eki.technology/aprende/',
            'external': True,
            'icon': 'menu_book',
            'x': 26,
            'y': 26,
            'z': 18,
            'island': False,
        },
        {
            'id': 'portal',
            'label': 'Portal',
            'metric_label': 'B2B app.eki',
            'value': f'{empresas} orgs activas' if empresas else 'Sin orgs',
            'detail': 'Mismos clientes que admin',
            'status': _nodo_status(empresas > 0),
            'url': 'https://app.eki.technology/portal/',
            'external': True,
            'icon': 'storefront',
            'x': 42,
            'y': 12,
            'z': 14,
            'island': False,
        },
        {
            'id': 'campo',
            'label': 'Campo',
            'metric_label': 'WhatsApp operativo',
            'value': (
                f'{est_activos} activos · {activos_7d} con señal 7d'
                if est_activos
                else 'Sin estudiantes'
            ),
            'detail': (
                f'{wa_24h} envíos 24h'
                + (f' · {wa_fallos_24h} fallos' if wa_fallos_24h else '')
                + (f' · {n_63021}×63021' if n_63021 else '')
            ),
            'status': _nodo_status(est_activos > 0, warn=sin_progreso >= 5),
            'url': '/admin/core/estudiante/',
            'external': False,
            'icon': 'sms',
            'x': 50,
            'y': 46,
            'z': 48,
            'island': False,
            'anchor': True,
        },
        {
            'id': 'empresas',
            'label': 'Empresas',
            'metric_label': 'Fichas Cliente',
            'value': f'{empresas} activas' if empresas else 'Sin datos',
            'detail': 'Orgs que pagan / operan cohortes',
            'status': _nodo_status(empresas > 0),
            'url': '/admin/core/cliente/',
            'external': False,
            'icon': 'apartment',
            'x': 70,
            'y': 16,
            'z': 16,
            'island': False,
        },
        {
            'id': 'campanas',
            'label': 'Campañas',
            'metric_label': 'Lanzamientos',
            'value': (
                f'{campanas_enviadas} ejecutadas · {campanas_7d} en 7d'
                if campanas_enviadas
                else 'Ninguna ejecutada'
            ),
            'detail': 'HSM / Content SID',
            'status': _nodo_status(
                campanas_enviadas > 0,
                warn=campanas_enviadas > 0 and campanas_7d == 0,
            ),
            'url': '/admin/core/campana/',
            'external': False,
            'icon': 'campaign',
            'x': 90,
            'y': 34,
            'z': 22,
            'island': False,
        },
        {
            'id': 'nat',
            'label': 'Nat',
            'metric_label': 'Bot comercial',
            'value': (
                f'{prospectos} prospectos B2B'
                if prospectos
                else 'Knowledge / CRM'
            ),
            'detail': 'No es el copiloto ops del admin',
            'status': 'ok',
            'url': '/admin/dashboard/?tab=commercial',
            'external': False,
            'icon': 'handshake',
            'x': 90,
            'y': 62,
            'z': 18,
            'island': False,
        },
        {
            'id': 'ia',
            'label': 'IA',
            'metric_label': 'Eventos recientes',
            'value': (
                f'{eventos_ia} en feed'
                + (f' · {eventos_ia_total} total' if eventos_ia_total > eventos_ia else '')
                if eventos_ia or eventos_ia_total
                else 'Sin eventos'
            ),
            'detail': 'Señales territoriales / tutor',
            'status': _nodo_status(eventos_ia > 0 or eventos_ia_total > 0),
            'url': '/admin/ai-ops/eventos/',
            'external': False,
            'icon': 'psychology',
            'x': 26,
            'y': 74,
            'z': 12,
            'island': False,
        },
        {
            'id': 'certs',
            'label': 'Certificados',
            'metric_label': 'Emitidos',
            'value': f'{certs} emitidos' if certs else 'Sin certificados',
            'detail': 'Auditoría en Sistema',
            'status': _nodo_status(certs > 0),
            'url': '/admin/envio-certificados/',
            'external': False,
            'icon': 'workspace_premium',
            'x': 54,
            'y': 78,
            'z': 16,
            'island': False,
        },
        {
            'id': 'impacto',
            'label': 'Éxito',
            'metric_label': 'Centro · avance',
            'value': (
                f'{int(round(avance))}% avance medio'
                if avance
                else 'Retención'
            ),
            'detail': f'{sin_progreso} sin progreso' if sin_progreso else 'Cohortes en marcha',
            'status': _nodo_status(
                certs > 0 or avance > 0,
                warn=avance > 0 and avance < 30,
            ),
            'url': '/admin/dashboard/?tab=retencion',
            'external': False,
            'icon': 'trending_up',
            'x': 74,
            'y': 80,
            'z': 20,
            'island': False,
        },
        {
            'id': 'infra',
            'label': 'Infra',
            'metric_label': 'Salud plataforma',
            'value': 'Monitor',
            'status': 'ok',
            'url': '/admin/infra/',
            'external': False,
            'icon': 'monitor_heart',
            'x': 8,
            'y': 78,
            'z': 6,
            'island': True,
            'detail': 'Celery · Redis · S3 · EB',
        },
        {
            'id': 'twilio',
            'label': 'Twilio',
            'metric_label': 'Canal WhatsApp',
            'value': (twilio_txt or 'Saldo').replace('Twilio ', ''),
            'status': _nodo_status(
                bool(wa_24h or est_activos),
                warn=wa_fallos_24h > 0 or n_63021 > 0,
            ),
            'url': '/admin/dashboard/?tab=ai_ops',
            'external': False,
            'icon': 'cell_tower',
            'x': 72,
            'y': 48,
            'z': 28,
            'island': False,
            'detail': f'{wa_24h} msgs 24h' + (f' · {n_63021} videos rechazados' if n_63021 else ''),
        },
        {
            'id': 'cobertura',
            'label': 'Cobertura',
            'metric_label': 'Colombia',
            'value': (
                f'{munis} municipios con gente'
                if munis
                else (f'{empresas} orgs' if empresas else 'Ver mapa')
            ),
            'detail': 'Mismo mapa de arriba',
            'status': _nodo_status(est_activos > 0 or empresas > 0),
            'url': '/admin/cobertura/',
            'external': False,
            'icon': 'map',
            'x': 12,
            'y': 48,
            'z': 14,
            'island': False,
        },
    ]
    # Studio e Infra aislados: sin aristas. Studio ↛ Aprende.
    edges = [
        ('campo', 'twilio'),
        ('campanas', 'twilio'),
        ('campo', 'aprende'),
        ('campo', 'portal'),
        ('campo', 'empresas'),
        ('campo', 'campanas'),
        ('campo', 'certs'),
        ('campo', 'impacto'),
        ('campo', 'cobertura'),
        ('cobertura', 'empresas'),
        ('aprende', 'ia'),
        ('portal', 'empresas'),
        ('empresas', 'campanas'),
        ('campanas', 'nat'),
        ('empresas', 'impacto'),
        ('certs', 'impacto'),
        ('ia', 'impacto'),
        ('nat', 'impacto'),
    ]
    by_id = {n['id']: n for n in nodos}
    aristas = []
    for a, b in edges:
        if a in ('studio', 'infra') or b in ('studio', 'infra'):
            continue
        if {a, b} == {'studio', 'aprende'}:
            continue
        na, nb = by_id[a], by_id[b]
        aristas.append(
            {
                'from': a,
                'to': b,
                'x1': na['x'],
                'y1': na['y'],
                'x2': nb['x'],
                'y2': nb['y'],
            }
        )
    return {
        'nodos': nodos,
        'aristas': aristas,
        'nota': (
            'Números del admin ahora: estudiantes, envíos WA 24h, campañas, certificados, '
            'mapa y saldo Twilio. Studio e Infra siguen sin cables (productos / monitor).'
        ),
    }