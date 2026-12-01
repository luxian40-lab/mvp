"""Panel ejecutivo = Inicio del admin (/admin/)."""
from __future__ import annotations

from typing import Any

from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.timesince import timesince

from core.models import Curso, Estudiante, ProgresoEstudiante
from core.admin_vistas.panel_snapshot import _build_panel_snapshot_uncached
from core.admin_vistas.snapshot_ecosistema import _build_ecosistema


def _pct_delta(hoy: int, ayer: int) -> int | None:
    """% vs base. Sin base no fingimos 100%."""
    if ayer <= 0:
        return None
    return int(round(((hoy - ayer) / ayer) * 100))


def _relativo(dt) -> str:
    if not dt:
        return ''
    try:
        return f'Hace {timesince(dt, timezone.now()).split(",")[0]}'
    except Exception:
        return ''


def _avg_avance_pct() -> float:
    """% promedio de avance (denominador = módulos publicados WA)."""
    from collections import defaultdict

    from core.models import Curso, ModuloCompletado
    from core.curso.modulo_publicacion import modulos_publicados_wa_qs

    qs = list(
        ProgresoEstudiante.objects.filter(curso_id__isnull=False)
        .only('id', 'curso_id')
        .order_by('id')[:800]
    )
    if not qs:
        return 0.0
    curso_ids = {p.curso_id for p in qs if p.curso_id}
    cursos = {c.id: c for c in Curso.objects.filter(id__in=curso_ids)}
    pub_by_curso: dict[int, set[int]] = {}
    for cid, curso in cursos.items():
        pub_by_curso[cid] = set(
            modulos_publicados_wa_qs(curso).values_list('id', flat=True)
        )
    done_by_prog: dict[int, set[int]] = defaultdict(set)
    for progreso_id, modulo_id in ModuloCompletado.objects.filter(
        progreso_id__in=[p.id for p in qs]
    ).values_list('progreso_id', 'modulo_id'):
        done_by_prog[progreso_id].add(modulo_id)
    rows: list[float] = []
    for prog in qs:
        pub_ids = pub_by_curso.get(prog.curso_id) or set()
        total = len(pub_ids)
        if total <= 0:
            continue
        done = len(done_by_prog[prog.id] & pub_ids)
        rows.append(done / total)
    if not rows:
        total_p = ProgresoEstudiante.objects.count()
        if not total_p:
            return 0.0
        done = ProgresoEstudiante.objects.filter(completado=True).count()
        return (done / total_p) * 100.0
    return (sum(rows) / len(rows)) * 100.0


def _gasto_llm_panel() -> dict:
    """Gasto estimado. Si la tabla aún no existe, el panel sigue."""
    try:
        from django.db.models import Sum
        from django.utils import timezone

        from core.models import Estudiante
        from core.agentes.models_uso_llm import UsoLLM
        from core.agentes.presupuesto_llm import dia_bogota

        hoy = dia_bogota()
        inicio = timezone.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        mes = inicio.replace(day=1)
        total_hoy = UsoLLM.objects.filter(creado__gte=inicio).aggregate(s=Sum('costo_usd_est'))['s'] or 0
        total_mes = UsoLLM.objects.filter(creado__gte=mes).aggregate(s=Sum('costo_usd_est'))['s'] or 0
        activos = Estudiante.objects.filter(activo=True).count()
        por_est = (total_hoy / activos) if activos else total_hoy
        return {
            'dia': hoy,
            'hoy': f'{total_hoy:.4f}',
            'mes': f'{total_mes:.4f}',
            'por_estudiante': f'{por_est:.6f}',
        }
    except Exception:
        return {}


def build_panel_snapshot(*, force: bool = False) -> dict[str, Any]:
    """KPIs y bloques del Panel (Inicio). Cache corto para no pesar /admin/."""
    from django.core.cache import cache

    cache_key = 'admin_panel_snapshot_v9'
    if not force:
        cached = cache.get(cache_key)
        if cached:
            return cached
    snap = _build_panel_snapshot_uncached()
    cache.set(cache_key, snap, 45)
    return snap


def unfold_dashboard_callback(request, context):
    """
    Unfold DASHBOARD_CALLBACK nativo: inyecta el inicio en /admin/.
    """
    from django.urls import reverse

    from core.admin.home_data import home_para

    user = getattr(request, 'user', None)
    context.update(
        {
            'inicio': home_para(user),
            'conversaciones_url': reverse('conversaciones'),
            'dashboard_url': reverse('dashboard_unificado'),
            'dashboard_control_url': reverse('dashboard_unificado'),
            'dashboard_analytics_url': reverse('dashboard_analytics'),
        }
    )
    return context


@staff_member_required
def admin_panel_view(request):
    """Compat: el Panel vive en Inicio (/admin/)."""
    return redirect('admin:index')
