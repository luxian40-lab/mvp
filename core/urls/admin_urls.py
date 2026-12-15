from django.urls import path
from django.views.generic import RedirectView

from core.analitica.dashboard_avanzado import exportar_metricas_excel
from core.analitica.dashboard_redirects import (
    redirect_dashboard_analytics,
    redirect_dashboard_antiguo,
    redirect_dashboard_gerencial,
    redirect_dashboard_metrics,
    redirect_dashboard_reportes,
)
from core.views import (
    bot_comercial_admin_view,
    calendario_campanas_view,
    conversaciones_view,
    dashboard_unificado,
    dashboard_unificado_resumen_data,
    descargar_reportes,
    importar_estudiantes,
    importar_prospectos,
    instrucciones_view,
    subir_documento_curso,
    generando_curso_ia,
    api_estado_curso_ia,
    test_email_gmail_view,
    vista_previa_curso_ia,
)
from core.admin_vistas.views_admin_analytics import (
    api_metricas_json,
    detalle_estudiante,
    exportar_metricas_csv,
    api_modulos_curso_json,
    api_guardar_metas_empresa,
)
from core.admin_vistas.views_analytics import api_grupos_por_empresa, gei_panel_view
from core.admin_vistas.views_eventos_ia import ai_ops_eventos_view, ai_ops_replay_view, api_eventos_ia_json
from core.admin_vistas.views_knowledge_studio import knowledge_studio_revisar, knowledge_studio_view
from core.admin_vistas.views_reportes import descargar_reporte_xlsx
from core.admin_vistas.views_admin_home import admin_inicio_actualizar, admin_inicio_lineas
from core.admin_vistas.views_cobertura_admin import (
    cobertura_admin_api,
    cobertura_admin_municipios_geojson,
    cobertura_admin_view,
)
from core.admin_vistas.views_avance_reset import ajustar_avance_view
from core.admin_vistas.views_campana_meta_dia import campana_meta_dia_view
from core.admin_vistas.views_gamificacion_ajuste import gamificacion_ajuste_view
from core.admin_vistas.views_certificados_presenciales import certificados_presenciales_view
from core.admin_vistas.views_envio_certificados import envio_certificados_view
from core.admin_vistas.views_drip_estudiantes import drip_estudiantes_view
from core.admin_vistas.views_push_estudiantes import push_estudiantes_view
from core.admin_vistas.views_retencion_admin import retencion_admin_agente, retencion_admin_view
from core.puentes import aula_web_admin_view
from core.admin_vistas.views_infra_admin import infra_monitor_api, infra_monitor_view
from core.admin_vistas.views_sistema_conservacion import sistema_conservacion_view
from core.admin_vistas.views_lineas_admin import lineas_admin_view
from core.admin_vistas.views_laboratorio import laboratorio_view
from core.admin_vistas.views_territorio_alertas import territorio_alertas_view
from core.admin_vistas.views_copiar_curso import copiar_curso_cliente_view
from core.admin_vistas.views_admin_panel import admin_panel_view
from core.admin_vistas.views_copiloto_admin import copiloto_ask_view, copiloto_ops_view
from core.admin_vistas.views_module_builder import module_builder_probar_persona, module_builder_view
from core.admin_vistas.views_curso_nuevo import curso_nuevo_wizard
from core.admin_vistas.views_course_engine_studio import course_engine_studio_view
from core.admin_vistas.views_novedades_eki import novedades_eki_view

urlpatterns = [
    path('admin/novedades-eki/', novedades_eki_view, name='novedades_eki'),
    path('admin/copiloto/', copiloto_ops_view, name='copiloto_ops'),
    path('admin/copiloto/ask/', copiloto_ask_view, name='copiloto_ask'),
    path('admin/panel/', admin_panel_view, name='admin_panel'),
    path('admin/dashboard/', dashboard_unificado, name='dashboard_unificado'),
    path(
        'admin/dashboard/resumen-data/',
        dashboard_unificado_resumen_data,
        name='dashboard_unificado_resumen_data',
    ),
    path('admin/dashboard-antiguo/', redirect_dashboard_antiguo, name='dashboard_antiguo'),
    path('admin/descargar-reportes/', descargar_reportes, name='descargar_reportes'),
    path('admin/importar-estudiantes/', importar_estudiantes, name='importar_estudiantes'),
    path('admin/importar-prospectos/', importar_prospectos, name='importar_prospectos'),
    path('admin/calendario/', calendario_campanas_view, name='calendario_campanas'),
    path('admin/conversaciones/', conversaciones_view, name='conversaciones'),
    path('admin/copiar-curso/', copiar_curso_cliente_view, name='copiar_curso_cliente'),
    path('admin/instruccion/', instrucciones_view, name='instruccion_alias'),
    path('admin/instrucciones/', instrucciones_view, name='instrucciones'),
    path('admin/bot-comercial/', bot_comercial_admin_view, name='bot_comercial_admin_view'),
    path('admin/test-email/', test_email_gmail_view, name='test_email_gmail'),
    path('admin/dashboard-metrics/', redirect_dashboard_metrics, name='dashboard_metrics'),
    path('admin/dashboard-metrics/exportar/', exportar_metricas_excel, name='exportar_metricas_excel'),
    path('admin/dashboard-analytics/', redirect_dashboard_analytics, name='dashboard_analytics_view'),
    path('admin/analytics/', redirect_dashboard_analytics, name='dashboard_analytics'),
    path('admin/analytics/export/', exportar_metricas_csv, name='exportar_metricas_csv'),
    path('admin/analytics/api/', api_metricas_json, name='api_metricas_json'),
    path('admin/analytics/api/modulos/', api_modulos_curso_json, name='api_modulos_curso'),
    path('admin/analytics/api/metas/', api_guardar_metas_empresa, name='api_guardar_metas_empresa'),
    path('admin/analytics/api/grupos/', api_grupos_por_empresa, name='api_grupos_por_empresa'),
    path('admin/analytics/estudiante/<int:estudiante_id>/', detalle_estudiante, name='detalle_estudiante'),
    path('admin/reportes-avanzados/', redirect_dashboard_reportes, name='dashboard_reportes_avanzados'),
    path('admin/reportes-avanzados/descargar/', descargar_reporte_xlsx, name='descargar_reporte_xlsx'),
    path('admin/crear-curso-ia/', subir_documento_curso, name='subir_documento_curso'),
    path('admin/crear-curso-ia/generando/', generando_curso_ia, name='generando_curso_ia'),
    path('admin/crear-curso-ia/estado/', api_estado_curso_ia, name='api_estado_curso_ia'),
    path('admin/vista-previa-curso-ia/', vista_previa_curso_ia, name='vista_previa_curso_ia'),
    path('admin/dashboard-gerencial/', redirect_dashboard_gerencial, name='dashboard_gerencial'),
    path('admin/gei/panel/', gei_panel_view, name='gei_panel'),
    path('admin/ai-ops/eventos/', ai_ops_eventos_view, name='ai_ops_eventos'),
    path('admin/ai-ops/api/eventos/', api_eventos_ia_json, name='api_eventos_ia'),
    path('admin/ai-ops/replay/<uuid:trace_id>/', ai_ops_replay_view, name='ai_ops_replay'),
    path('admin/cobertura/', cobertura_admin_view, name='admin_cobertura_mapa'),
    path('admin/cobertura/datos.json', cobertura_admin_api, name='admin_cobertura_api'),
    path('admin/cobertura/municipios.geojson', cobertura_admin_municipios_geojson, name='admin_cobertura_geojson'),
    path('admin/drip-estudiantes/', drip_estudiantes_view, name='admin_drip_estudiantes'),
    path('admin/ajustar-avance/', ajustar_avance_view, name='admin_ajustar_avance'),
    path('admin/campana-meta/', campana_meta_dia_view, name='admin_campana_meta_dia'),
    path('admin/gamificacion-ajuste/', gamificacion_ajuste_view, name='admin_gamificacion_ajuste'),
    path('admin/certificados-presenciales/', certificados_presenciales_view, name='admin_certificados_presenciales'),
    path('admin/envio-certificados/', envio_certificados_view, name='admin_envio_certificados'),
    path('admin/push-estudiantes/', push_estudiantes_view, name='admin_push_estudiantes'),
    path('admin/retencion/', retencion_admin_view, name='admin_retencion'),
    path('admin/retencion/agente/', retencion_admin_agente, name='admin_retencion_agente'),
    path('admin/aula-web/', aula_web_admin_view, name='admin_aula_web'),
    path('admin/portal-estudio/', RedirectView.as_view(url='/admin/aula-web/', permanent=False), name='admin_portal_estudio'),
    path('admin/knowledge-studio/', knowledge_studio_view, name='knowledge_studio'),
    path(
        'admin/knowledge-studio/revisar/<int:candidata_id>/',
        knowledge_studio_revisar,
        name='knowledge_studio_revisar',
    ),
    path('admin/inicio/lineas.json', admin_inicio_lineas, name='admin_inicio_lineas'),
    path('admin/lineas/', lineas_admin_view, name='admin_lineas_meta'),
    path('admin/inicio/actualizar/', admin_inicio_actualizar, name='admin_inicio_actualizar'),
    path('admin/laboratorio/', laboratorio_view, name='laboratorio_agentes'),
    path('admin/infra/', infra_monitor_view, name='admin_infra_monitor'),
    path('admin/sistema/conservacion/', sistema_conservacion_view, name='admin_sistema_conservacion'),
    path('admin/infra/api/', infra_monitor_api, name='admin_infra_monitor_api'),
    path(
        'admin/territorio-alertas/',
        territorio_alertas_view,
        name='admin_territorio_alertas',
    ),
    path(
        'admin/module-builder/<int:modulo_id>/probar-persona/',
        module_builder_probar_persona,
        name='admin_module_builder_probar_persona',
    ),
    path(
        'admin/module-builder/<int:modulo_id>/',
        module_builder_view,
        name='admin_module_builder',
    ),
    path(
        'admin/curso/<int:curso_id>/course-engine/',
        course_engine_studio_view,
        name='admin_course_engine_studio',
    ),
    path(
        'admin/curso-nuevo/',
        curso_nuevo_wizard,
        name='admin_curso_nuevo',
    ),
]
