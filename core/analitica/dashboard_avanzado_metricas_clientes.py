"""Bloques clientes y estudiantes del dashboard métricas (extracto R6)."""
from django.db.models import Count, Q

from core.analitica.dashboard_avanzado_scopes import DashboardMetricasScopes
from core.analitica.models_extras import GrupoEstudiantes
from core.models import Cliente


def metricas_dashboard_clientes_estudiantes(scopes: DashboardMetricasScopes) -> dict:
    cliente_filtro = scopes.cliente_filtro
    grupo_filtro = scopes.grupo_filtro
    clientes_q = scopes.clientes_q
    estudiantes_q = scopes.estudiantes_q
    whatsapp_q = scopes.whatsapp_q
    hace_30_dias = scopes.hace_30_dias
    hace_7_dias = scopes.hace_7_dias

    # ========== 1. MÉTRICAS DE CLIENTES ==========
    total_clientes = clientes_q.count()
    clientes_activos = clientes_q.filter(activo=True).count() if hasattr(Cliente, 'activo') else total_clientes

    grupos_disponibles = GrupoEstudiantes.objects.all().order_by('nombre')
    if cliente_filtro:
        grupos_disponibles = grupos_disponibles.filter(
            Q(cliente_id=cliente_filtro) | Q(cliente__isnull=True)
        )
    grupos_detalle = []
    for grupo in grupos_disponibles:
        estudiantes_grupo = estudiantes_q.filter(grupos__id=grupo.id).distinct()
        if grupo_filtro and grupo.id != grupo_filtro:
            continue
        grupos_detalle.append({
            'id': grupo.id,
            'nombre': grupo.nombre,
            'emoji': grupo.emoji or '👥',
            'total_estudiantes': estudiantes_grupo.count(),
            'estudiantes_activos': estudiantes_grupo.filter(activo=True).count(),
        })

    clientes_detalle = []
    clientes_labels = []
    clientes_estudiantes_data = []
    clientes_mensajes_data = []

    for cliente in clientes_q:
        estudiantes_cliente = estudiantes_q.filter(cliente=cliente)
        estudiantes_activos_cliente = estudiantes_cliente.filter(activo=True).count()
        mensajes_cliente = whatsapp_q.filter(
            telefono__in=estudiantes_cliente.values_list('telefono', flat=True)
        ).count()

        clientes_detalle.append({
            'nombre': cliente.nombre,
            'total_estudiantes': estudiantes_cliente.count(),
            'estudiantes_activos': estudiantes_activos_cliente,
            'mensajes': mensajes_cliente,
        })

        clientes_labels.append(cliente.nombre[:15])
        clientes_estudiantes_data.append(estudiantes_cliente.count())
        clientes_mensajes_data.append(mensajes_cliente)

    # ========== 2. MÉTRICAS DE ESTUDIANTES ==========
    total_estudiantes = estudiantes_q.count()
    estudiantes_activos = estudiantes_q.filter(activo=True).count()
    estudiantes_nuevos_30d = estudiantes_q.filter(fecha_registro__gte=hace_30_dias).count()
    estudiantes_nuevos_7d = estudiantes_q.filter(fecha_registro__gte=hace_7_dias).count()

    estudiantes_por_cliente = estudiantes_q.values('cliente__nombre').annotate(
        total=Count('id'),
        activos=Count('id', filter=Q(activo=True))
    ).order_by('-total')

    return {
        'total_clientes': total_clientes,
        'clientes_activos': clientes_activos,
        'grupos_disponibles': grupos_disponibles,
        'grupos_detalle': grupos_detalle,
        'clientes_detalle': clientes_detalle,
        'clientes_labels': clientes_labels,
        'clientes_estudiantes_data': clientes_estudiantes_data,
        'clientes_mensajes_data': clientes_mensajes_data,
        'total_estudiantes': total_estudiantes,
        'estudiantes_activos': estudiantes_activos,
        'estudiantes_nuevos_30d': estudiantes_nuevos_30d,
        'estudiantes_nuevos_7d': estudiantes_nuevos_7d,
        'estudiantes_por_cliente': estudiantes_por_cliente,
    }