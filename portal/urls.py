from django.urls import path
from . import views
from . import views_eki_ops
from . import views_gei
from . import views_campanas
from . import views_pqrs
from . import views_cobertura
from . import views_catalogo
from . import views_estudiantes
from . import views_cursos
from . import views_dashboard
from . import views_reportes
from . import views_hubs
from . import views_gamificacion
from . import views_conversaciones
from . import views_cuenta
from . import views_conocimiento
from . import views_analitica
from . import views_nat
from . import views_retencion
from . import curso_editor_api
from . import course_engine_views
from . import autoria_views
from . import password_reset


urlpatterns = [
    path('login/', views.portal_login, name='portal_login'),
    path('logout/', views.portal_logout, name='portal_logout'),
    path('primer-acceso/', views.portal_primer_acceso, name='portal_primer_acceso'),
    path('recuperar/', password_reset.portal_recuperar, name='portal_recuperar'),
    path(
        'recuperar/<uidb64>/<token>/',
        password_reset.portal_recuperar_confirmar,
        name='portal_recuperar_confirmar',
    ),
    path('dashboard/', views_dashboard.dashboard, name='portal_dashboard'),
    path('ops/', views_eki_ops.portal_eki_ops, name='portal_eki_ops'),
    path('ops/metricas/', views_eki_ops.portal_eki_ops_metricas, name='portal_eki_ops_metricas'),
    path('ops/metricas/exportar/', views_eki_ops.portal_eki_ops_metricas_export, name='portal_eki_ops_metricas_export'),
    path('ops/cursos/', views_eki_ops.portal_eki_ops_cursos, name='portal_eki_ops_cursos'),
    path('ops/estudiantes/', views_eki_ops.portal_eki_ops_estudiantes, name='portal_eki_ops_estudiantes'),
    path('ops/grupos/', views_eki_ops.portal_eki_ops_grupos, name='portal_eki_ops_grupos'),
    path('ops/campanas/', views_eki_ops.portal_eki_ops_campanas, name='portal_eki_ops_campanas'),
    path('ops/api/orgs/', curso_editor_api.api_orgs, name='portal_ops_api_orgs'),
    path('ops/api/cursos/', curso_editor_api.api_cursos, name='portal_ops_api_cursos'),
    path('ops/api/cursos/<int:curso_id>/', curso_editor_api.api_curso_detalle, name='portal_ops_api_curso'),
    path('ops/api/cursos/<int:curso_id>/modulos/', curso_editor_api.api_modulos_crear, name='portal_ops_api_modulos_crear'),
    path('ops/api/modulos/<int:modulo_id>/', curso_editor_api.api_modulo_detalle, name='portal_ops_api_modulo'),
    path('ops/api/modulos/<int:modulo_id>/secciones/', curso_editor_api.api_secciones_crear, name='portal_ops_api_secciones_crear'),
    path('ops/api/modulos/<int:modulo_id>/reordenar-pasos/', curso_editor_api.api_reordenar_pasos, name='portal_ops_api_reordenar'),
    path('ops/api/secciones/<int:seccion_id>/', curso_editor_api.api_seccion_detalle, name='portal_ops_api_seccion'),
    path('ops/api/secciones/<int:seccion_id>/pasos/', curso_editor_api.api_pasos_crear, name='portal_ops_api_pasos_crear'),
    path('ops/api/pasos/<int:paso_id>/', curso_editor_api.api_paso_detalle, name='portal_ops_api_paso'),
    path('metricas/', views_analitica.metricas_empresa, name='portal_metricas'),
    path('margen/', views_catalogo.portal_margen, name='portal_margen'),
    path('retencion/', views_retencion.portal_retencion, name='portal_retencion'),
    path('retencion/agente/', views_retencion.portal_retencion_agente, name='portal_retencion_agente'),
    path('gamificacion/', views_gamificacion.portal_gamificacion, name='portal_gamificacion'),
    path('empleabilidad/', views_cuenta.portal_empleabilidad, name='portal_empleabilidad'),
    path('cobertura/', views_cobertura.portal_cobertura, name='portal_cobertura'),
    path('cobertura/datos.json', views_cobertura.portal_cobertura_api, name='portal_cobertura_api'),
    path('cobertura/departamentos.geojson', views_cobertura.portal_cobertura_geojson, name='portal_cobertura_geojson'),
    path('cobertura/municipios.geojson', views_cobertura.portal_cobertura_municipios_geojson, name='portal_cobertura_municipios_geojson'),
    path('gei/', views_gei.portal_gei, name='portal_gei'),
    path('gei/exportar/', views_gei.portal_gei_exportar, name='portal_gei_exportar'),
    path('gei/sandbox/', views_gei.portal_gei_sandbox, name='portal_gei_sandbox'),
    path('gei/sandbox/<int:ficha_id>/', views_gei.portal_gei_sandbox_editar, name='portal_gei_sandbox_editar'),
    path('gei/<int:ficha_id>/', views_gei.portal_gei_detalle, name='portal_gei_detalle'),
    path('gei/formularios/', views_gei.portal_gei_formularios, name='portal_gei_formularios'),
    path('gei/formularios/<int:formulario_id>/', views_gei.portal_gei_formulario_editar, name='portal_gei_formulario_editar'),
    path('nat/', views_nat.portal_nat, name='portal_nat'),
    path('nat/ops/', views_nat.portal_nat_ops, name='portal_nat_ops'),
    path('nat/ops/exportar/', views_nat.portal_nat_ops_export, name='portal_nat_ops_export'),
    path('nat/documentos/', views_nat.portal_nat_documentos, name='portal_nat_documentos'),
    path('biblioteca/', views.portal_biblioteca, name='portal_biblioteca'),
    path('biblioteca/nuevo/', views.portal_biblioteca_crear, name='portal_biblioteca_crear'),
    path('biblioteca/<int:item_id>/editar/', views.portal_biblioteca_editar, name='portal_biblioteca_editar'),
    path('biblioteca/<int:item_id>/reindexar/', views.portal_biblioteca_reindexar, name='portal_biblioteca_reindexar'),
    path('biblioteca/reindexar-todo/', views.portal_biblioteca_reindexar_todo, name='portal_biblioteca_reindexar_todo'),
    path('biblioteca/subida-masiva/', views.portal_biblioteca_subida_masiva, name='portal_biblioteca_subida_masiva'),
    path('catalogo/', views_catalogo.portal_catalogo, name='portal_catalogo'),
    path('catalogo/nuevo/', views_catalogo.portal_catalogo_crear, name='portal_catalogo_crear'),
    path('catalogo/plantilla/', views_catalogo.portal_catalogo_plantilla, name='portal_catalogo_plantilla'),
    path('catalogo/importar/', views_catalogo.portal_catalogo_importar, name='portal_catalogo_importar'),
    path('catalogo/<int:item_id>/editar/', views_catalogo.portal_catalogo_editar, name='portal_catalogo_editar'),
    path('precios/', views_catalogo.portal_precios, name='portal_precios'),
    path('precios/nuevo/', views_catalogo.portal_precios_crear, name='portal_precios_crear'),
    path('precios/<int:item_id>/editar/', views_catalogo.portal_precios_editar, name='portal_precios_editar'),
    path('campanas/', views_campanas.campanas_lista, name='portal_campanas'),
    path('campanas/<int:campana_id>/', views_campanas.campana_detalle, name='portal_campana_detalle'),
    path('conversaciones/', views_conversaciones.portal_conversaciones, name='portal_conversaciones'),
    path('timeline/', views_conversaciones.portal_timeline, name='portal_timeline'),
    path('usuarios/', views_cuenta.portal_usuarios, name='portal_usuarios'),
    path('feedback/', views_cuenta.portal_feedback, name='portal_feedback'),
    path('conocimiento/', views_conocimiento.portal_conocimiento, name='portal_conocimiento'),
    path('gei/parametros/', views_gei.portal_gei_parametros, name='portal_gei_parametros'),
    path('estudiantes/', views_estudiantes.estudiantes, name='portal_estudiantes'),
    path('estudiantes/exportar/', views_estudiantes.exportar_estudiantes_excel, name='portal_exportar_estudiantes'),
    path('estudiantes/exportar/avance/', views_estudiantes.exportar_avance_excel, name='portal_exportar_avance'),
    path('reportes/', views_reportes.portal_reportes, name='portal_reportes'),
    path('estudiantes/<int:estudiante_id>/', views_estudiantes.estudiante_detalle, name='portal_estudiante_detalle'),
    path('analitica/', views_analitica.portal_analitica, name='portal_analitica'),
    path('analitica/nps/', views_analitica.portal_analitica_nps, name='portal_analitica_nps'),
    path('analitica/personas/', views_analitica.portal_analitica_personas, name='portal_analitica_personas'),
    path('analitica/cursos/', views_analitica.portal_analitica_cursos, name='portal_analitica_cursos'),
    path(
        'analitica/cursos/<int:curso_id>/',
        views_analitica.portal_analitica_curso_inscritos,
        name='portal_analitica_curso_inscritos',
    ),
    path('soporte/', views_hubs.portal_soporte_hub, name='portal_soporte'),
    path('configuracion/', views_hubs.portal_configuracion, name='portal_configuracion'),
    path('cursos/', views_cursos.cursos_lista, name='portal_cursos'),
    path('cursos/nuevo/', views_cursos.portal_curso_crear_stub, name='portal_curso_crear_stub'),
    path('cursos/<int:curso_id>/flujo/', views_cursos.portal_curso_flujo, name='portal_curso_flujo'),
    path('cursos/<int:curso_id>/modulos/agregar/', views_cursos.portal_curso_agregar_modulo, name='portal_curso_agregar_modulo'),
    path('cursos/<int:curso_id>/course-engine/', course_engine_views.portal_curso_course_engine, name='portal_curso_course_engine'),
    path('cursos/<int:curso_id>/autoria/', autoria_views.portal_curso_autoria, name='portal_curso_autoria'),
    path(
        'api/autoria/cursos/<int:curso_id>/estructura/',
        autoria_views.api_autoria_estructura,
        name='portal_api_autoria_estructura',
    ),
    path(
        'api/autoria/cursos/<int:curso_id>/modulos/',
        autoria_views.api_autoria_crear_modulo,
        name='portal_api_autoria_modulo',
    ),
    path(
        'api/autoria/cursos/<int:curso_id>/preview/',
        autoria_views.api_autoria_preview,
        name='portal_api_autoria_preview',
    ),
    path(
        'api/autoria/cursos/<int:curso_id>/publicar/',
        autoria_views.api_autoria_publicar,
        name='portal_api_autoria_publicar',
    ),
    path(
        'api/autoria/bloques/<int:bloque_id>/mensajes/',
        autoria_views.api_autoria_crear_mensaje,
        name='portal_api_autoria_mensaje',
    ),
    path('course-engine/status/<str:run_id>/', course_engine_views.api_course_engine_status, name='portal_ce_status'),
    path('certificados/', views.portal_certificados, name='portal_certificados'),
    path('pqrs/', views_pqrs.pqrs_lista, name='portal_pqrs'),
    path('pqrs/<int:pqrs_id>/', views_pqrs.pqrs_detalle, name='portal_pqrs_detalle'),
    # FAQ organización — oculto del menú por ahora (ruta viva para no romper bookmarks)
    path('faq-organizacion/', views_pqrs.faq_organizacion_lista, name='portal_faq_organizacion'),
    path('perfil/', views_cuenta.perfil_organizacion, name='portal_perfil'),
    path('suscripcion/', views_cuenta.portal_suscripcion, name='portal_suscripcion'),
    path('suscripcion-vencida/', views_cuenta.suscripcion_vencida, name='portal_vencida'),
]
