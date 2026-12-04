"""Tablas de detalle del dashboard unificado (?detalle=1 / export)."""
from django.db.models import Count, Q


def _dashboard_armar_detalle(
    *,
    estudiantes_q,
    progreso_q,
    whatsapp_q,
    clientes_all,
    cliente_id,
    curso_id,
    fecha_inicio_dt,
    fecha_fin_dt,
    municipio_filtro,
    modulo_hasta_numero,
):
    """Filas de estudiantes, clientes y tickets cuando incluir_detalle=True."""
    est_q = estudiantes_q.select_related('cliente').prefetch_related('grupos')
    if municipio_filtro:
        est_q = est_q.filter(municipio=municipio_filtro)

    est_ids = list(est_q[:200].values_list('id', flat=True))

    puntos_map = {}
    try:
        from core.gamificacion import PerfilGamificacion as PG_detail

        puntos_map = dict(
            PG_detail.objects.filter(estudiante_id__in=est_ids).values_list('estudiante_id', 'puntos_totales')
        )
    except Exception:
        puntos_map = {}

    progresos_rows = (
        progreso_q.filter(estudiante_id__in=est_ids)
        .select_related('estudiante', 'estudiante__cliente', 'curso', 'modulo_actual')
        .prefetch_related('estudiante__grupos')
        .annotate(
            total_mods=Count('curso__modulos', distinct=True),
            mods_comp=Count('modulos_completados', distinct=True),
        )
        .order_by('estudiante__nombre', 'curso__nombre')
    )

    seen_estudiante_sin_progreso = set()
    from core.curso.drip_schedule import avance_sobre_modulos, estudiante_llego_hasta_modulo, modulos_para_metricas

    estudiantes_detalle = []
    for progreso in progresos_rows:
        est = progreso.estudiante
        if modulo_hasta_numero is not None and not estudiante_llego_hasta_modulo(progreso, modulo_hasta_numero):
            continue
        seen_estudiante_sin_progreso.add(est.id)
        total_mods = progreso.total_mods or 0
        mods_comp = progreso.mods_comp or 0
        avance = round(mods_comp / total_mods * 100) if total_mods > 0 else 0
        mods_drip = modulos_para_metricas(
            est,
            progreso.curso,
            modulo_hasta_numero=modulo_hasta_numero,
            usar_drip_calendario=modulo_hasta_numero is None,
        )
        comps_drip, total_drip, avance_drip = avance_sobre_modulos(progreso, mods_drip)
        if progreso.completado:
            estado_avance = 'Completado'
            modulo_txt = 'Curso completado'
        elif progreso.modulo_actual_id and progreso.modulo_actual:
            estado_avance = 'En curso'
            m = progreso.modulo_actual
            modulo_txt = f'M{m.numero} · {m.titulo}'
        elif avance > 0:
            estado_avance = 'En curso'
            modulo_txt = f'En curso ({mods_comp}/{total_mods} módulos)'
        else:
            estado_avance = 'Sin avance'
            modulo_txt = 'Sin iniciar'
        grupos_txt = ', '.join(sorted(g.nombre for g in est.grupos.all())) or '-'
        estudiantes_detalle.append({
            'nombre': est.nombre,
            'cedula': est.cedula,
            'telefono': (est.telefono or '').strip() or '-',
            'organizacion': est.cliente.nombre if est.cliente else '-',
            'municipio': est.municipio or '-',
            'curso': progreso.curso.nombre if progreso.curso_id else '-',
            'modulo_actual': modulo_txt,
            'modulos_completados': f'{mods_comp}/{total_mods}' if total_mods else '-',
            'modulos_drip': f'{comps_drip}/{total_drip}' if total_drip else '-',
            'avance': avance,
            'avance_drip': avance_drip,
            'puntos': puntos_map.get(est.id, 0),
            'grupos': grupos_txt,
            'estado_avance': estado_avance,
        })

    for est in est_q.filter(id__in=est_ids).exclude(id__in=seen_estudiante_sin_progreso):
        grupos_txt = ', '.join(sorted(g.nombre for g in est.grupos.all())) or '-'
        estudiantes_detalle.append({
            'nombre': est.nombre,
            'cedula': est.cedula,
            'telefono': (est.telefono or '').strip() or '-',
            'organizacion': est.cliente.nombre if est.cliente else '-',
            'municipio': est.municipio or '-',
            'curso': '-',
            'modulo_actual': '-',
            'modulos_completados': '-',
            'modulos_drip': '-',
            'avance': 0,
            'avance_drip': 0,
            'puntos': puntos_map.get(est.id, 0),
            'grupos': grupos_txt,
            'estado_avance': 'Sin inscripción',
        })

    clientes_detalle = []
    clientes_iter = clientes_all if not cliente_id else clientes_all.filter(id=cliente_id)
    for c in clientes_iter:
        est_cliente = estudiantes_q.filter(cliente=c)
        n_est = est_cliente.count()
        tels = est_cliente.exclude(telefono='').values_list('telefono', flat=True)
        progreso_cliente = progreso_q.filter(estudiante__cliente=c)

        whatsapp_cliente = whatsapp_q.filter(
            Q(estudiante__cliente=c) | Q(telefono__in=tels)
        ).distinct()

        clientes_detalle.append({
            'nombre': c.nombre,
            'cursos': progreso_cliente.values('curso_id').distinct().count(),
            'estudiantes': n_est,
            'uso_audio': whatsapp_cliente.filter(es_audio=True).count(),
            'uso_ia': whatsapp_cliente.filter(agente_usado__isnull=False).exclude(agente_usado='').count(),
            'cursos_completados': progreso_cliente.filter(completado=True).count(),
        })

    tickets_soporte = []
    try:
        from core.models import SolicitudSoporte

        tickets_soporte_q = SolicitudSoporte.objects.select_related('estudiante')
        if cliente_id:
            tickets_soporte_q = tickets_soporte_q.filter(estudiante__cliente_id=cliente_id)
        if curso_id:
            tickets_soporte_q = tickets_soporte_q.filter(estudiante__progresos__curso_id=curso_id).distinct()
        if fecha_inicio_dt:
            tickets_soporte_q = tickets_soporte_q.filter(fecha_solicitud__date__gte=fecha_inicio_dt)
        if fecha_fin_dt:
            tickets_soporte_q = tickets_soporte_q.filter(fecha_solicitud__date__lte=fecha_fin_dt)
        tickets_soporte = tickets_soporte_q.order_by('-fecha_solicitud')[:50]
    except Exception:
        tickets_soporte = []

    return estudiantes_detalle, clientes_detalle, tickets_soporte