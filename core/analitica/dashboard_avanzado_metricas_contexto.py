"""Armado del contexto del template dashboard métricas (extracto R6)."""
import json

from django.utils import timezone as dj_tz

from core.analitica.dashboard_avanzado_scopes import DashboardMetricasScopes
from core.models import Cliente


def contexto_dashboard_metricas(
    scopes: DashboardMetricasScopes,
    clientes: dict,
    mensajeria: dict,
    gei: dict,
    operaciones: dict,
    presentacion: dict,
) -> dict:
    ahora_tz = scopes.ahora_tz
    cliente_filtro = scopes.cliente_filtro
    grupo_filtro = scopes.grupo_filtro

    context = {
        'kpis': presentacion['kpis'],
        'alertas': presentacion['alertas'],

        'total_clientes': clientes['total_clientes'],
        'clientes_activos': clientes['clientes_activos'],
        'clientes': Cliente.objects.all().order_by('nombre'),
        'cliente_filtro': cliente_filtro,
        'grupos_disponibles': clientes['grupos_disponibles'],
        'grupo_filtro': grupo_filtro,
        'grupos_detalle': clientes['grupos_detalle'],
        'clientes_detalle': clientes['clientes_detalle'],
        'clientes_labels_json': json.dumps(clientes['clientes_labels']),
        'clientes_estudiantes_json': json.dumps(clientes['clientes_estudiantes_data']),
        'clientes_mensajes_json': json.dumps(clientes['clientes_mensajes_data']),

        'total_estudiantes': clientes['total_estudiantes'],
        'estudiantes_activos': clientes['estudiantes_activos'],
        'estudiantes_nuevos_30d': clientes['estudiantes_nuevos_30d'],
        'estudiantes_nuevos_7d': clientes['estudiantes_nuevos_7d'],
        'estudiantes_por_cliente': clientes['estudiantes_por_cliente'],

        'total_mensajes': mensajeria['total_mensajes'],
        'mensajes_24h': mensajeria['mensajes_24h'],
        'mensajes_7d': mensajeria['mensajes_7d'],
        'mensajes_30d': mensajeria['mensajes_30d'],
        'mensajes_enviados': mensajeria['mensajes_enviados'],
        'mensajes_recibidos': mensajeria['mensajes_recibidos'],
        'mensajes_error': mensajeria['mensajes_error'],
        'mensajes_recibidos_confirmados': mensajeria['mensajes_recibidos_confirmados'],
        'mensajes_entregados': mensajeria['mensajes_entregados'],
        'mensajes_abiertos': mensajeria['mensajes_abiertos'],
        'mensajes_en_transito': mensajeria['mensajes_en_transito'],
        'estudiantes_abrieron': list(mensajeria['estudiantes_abrieron']),
        'aperturas_whatsapp': mensajeria['aperturas_whatsapp'],
        'bot_comercial_sent': mensajeria['bot_comercial_sent'],
        'bot_comercial_read': mensajeria['bot_comercial_read'],
        'bot_comercial_delivered': mensajeria['bot_comercial_delivered'],
        'tasa_exito_mensajes': round(mensajeria['tasa_exito_mensajes'], 1),

        'gei_disponible': gei['gei_disponible'],
        'gei_fichas_total': gei['gei_fichas_total'],
        'gei_fichas_30d': gei['gei_fichas_30d'],
        'gei_sesiones_activas': gei['gei_sesiones_activas'],
        'gei_sesiones_completadas_30d': gei['gei_sesiones_completadas_30d'],
        'gei_promedio_completitud': round(gei['gei_promedio_completitud'], 1),
        'gei_fichas_completas': gei['gei_fichas_completas'],
        'gei_fichas_parciales': gei['gei_fichas_parciales'],
        'gei_fichas_pendientes': gei['gei_fichas_pendientes'],
        'gei_campo_menor': gei['gei_campo_menor'],
        'gei_tiempo_promedio_min': gei['gei_tiempo_promedio_min'],

        'total_campanas': operaciones['total_campanas'],
        'campanas_ejecutadas': operaciones['campanas_ejecutadas'],
        'campanas_programadas': operaciones['campanas_programadas'],
        'total_envios_campanas': operaciones['total_envios_campanas'],
        'envios_exitosos': operaciones['envios_exitosos'],
        'envios_fallidos': operaciones['envios_fallidos'],
        'tasa_exito_campanas': round(operaciones['tasa_exito_campanas'], 1),

        'total_cursos': operaciones['total_cursos'],
        'cursos_activos': operaciones['cursos_activos'],
        'estudiantes_inscritos': operaciones['estudiantes_inscritos'],
        'cursos_completados': operaciones['cursos_completados'],
        'cursos_en_proceso': operaciones['cursos_en_proceso'],
        'modulos_completados': operaciones['modulos_completados'],
        'estudiantes_iniciaron_y_abandonaron': operaciones['estudiantes_iniciaron_y_abandonaron'],
        'tasa_completacion': round(operaciones['tasa_completacion'], 1),
        'progreso_cursos': operaciones['progreso_cursos'],

        'total_plantillas': operaciones['total_plantillas'],
        'plantillas_activas': operaciones['plantillas_activas'],
        'plantillas_twilio': operaciones['plantillas_twilio'],
        'top_plantillas': operaciones['top_plantillas'],

        'total_puntos_otorgados': operaciones['total_puntos_otorgados'],
        'total_puntos_canjeados': operaciones['total_puntos_canjeados'],
        'total_badges': operaciones['total_badges'],
        'badges_otorgados': operaciones['badges_otorgados'],
        'perfiles_gamificacion': operaciones['perfiles_gamificacion'],

        'total_solicitudes': operaciones['total_solicitudes'],
        'solicitudes_pendientes': operaciones['solicitudes_pendientes'],
        'solicitudes_atendiendo': operaciones['solicitudes_atendiendo'],
        'solicitudes_resueltas': operaciones['solicitudes_resueltas'],

        'total_certificados': operaciones['total_certificados'],
        'certificados_generados_30d': operaciones['certificados_generados_30d'],

        'fechas_json': json.dumps(operaciones['fechas']),
        'mensajes_diarios_json': json.dumps(operaciones['mensajes_diarios']),
        'envios_diarios_json': json.dumps(operaciones['envios_diarios']),

        'fecha_actualizacion': dj_tz.localtime(ahora_tz).strftime('%d/%m/%Y %H:%M'),
    }
    return context