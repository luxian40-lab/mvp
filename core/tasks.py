"""Reexport de tareas Celery (R4). Los cuerpos viven en core.tareas.*.

Los nombres Celery siguen siendo core.tasks.* (beat, routes, patches).
"""
from __future__ import annotations

from core.tareas.campanas import (
    correlacionar_alertas_territoriales,
    reenganche_inactivos_diario,
    reenganche_drip_content_diario,
    enviar_campanas_programadas,
    ejecutar_campana_async,
    sincronizar_plantillas_meta,
    sincronizar_catalogo_plantillas_meta,
    latido_beat,
    enviar_campanas_meta_programadas,
    ejecutar_campana_meta_async,
    vencer_outbox_enviando,
)
from core.tareas.webhooks import (
    procesar_respuesta_estudiante,
    procesar_bot_comercial_webhook_async,
    procesar_statuses_meta_async,
    procesar_sandbox_meta_async,
    procesar_twilio_webhook_async,
    ejecutar_llm_turno_whatsapp_async,
    continuar_entrega_marcada_async,
    # Helpers que tests/admin aún parchean o importan desde core.tasks
    _cortar_reentregas,
    _frenar_flood,
    _reintentar_si_lock,
    _guardar_webhook_fallido,
    _omitir_bandeja,
    _bajo_turno,
    _aviso_flood_texto,
    _aviso_flood_meta,
    _log_fallo_definitivo,
    _soltar_bandeja_si_fallo,
    _datos_webhook,
    _TareaWebhook,
    _TareaWebhookMeta,
    _WEBHOOK_TASK,
)
from core.tareas.certificados import (
    generar_certificado_async,
)
from core.tareas.ops import (
    actualizar_gamificacion_async,
    enviar_notificacion_async,
    enviar_archivo_modulo_async,
    enviar_reporte_clientes_semanal,
    generar_reporte_actividad,
    limpiar_logs_antiguos,
    enviar_email_org_admin_async,
)
from core.tareas.rag import (
    indexar_biblioteca_nat_por_id,
    indexar_documento_rag_por_id,
    procesar_zip_rag_comercial,
)
from core.tareas.media import (
    _curso_ia_cache_key,
    generar_curso_ia_async,
    encode_paso_modulo_media,
    generar_video_course_engine_async,
)
from core.tareas.analitica import (
    resumen_diario_padre,
    resumen_diario_cliente,
)
from core.tareas.canal import (
    sincronizar_numero_wa_estado,
)

__all__ = [
    'correlacionar_alertas_territoriales',
    'reenganche_inactivos_diario',
    'reenganche_drip_content_diario',
    'enviar_campanas_programadas',
    'ejecutar_campana_async',
    'sincronizar_plantillas_meta',
    'sincronizar_catalogo_plantillas_meta',
    'latido_beat',
    'enviar_campanas_meta_programadas',
    'ejecutar_campana_meta_async',
    'vencer_outbox_enviando',
    'procesar_respuesta_estudiante',
    'procesar_bot_comercial_webhook_async',
    'procesar_statuses_meta_async',
    'procesar_sandbox_meta_async',
    'procesar_twilio_webhook_async',
    'ejecutar_llm_turno_whatsapp_async',
    'continuar_entrega_marcada_async',
    'generar_certificado_async',
    'actualizar_gamificacion_async',
    'enviar_notificacion_async',
    'enviar_archivo_modulo_async',
    'enviar_reporte_clientes_semanal',
    'generar_reporte_actividad',
    'limpiar_logs_antiguos',
    'enviar_email_org_admin_async',
    'indexar_biblioteca_nat_por_id',
    'indexar_documento_rag_por_id',
    'procesar_zip_rag_comercial',
    'generar_curso_ia_async',
    'encode_paso_modulo_media',
    'generar_video_course_engine_async',
    'resumen_diario_padre',
    'resumen_diario_cliente',
    'sincronizar_numero_wa_estado',
]
