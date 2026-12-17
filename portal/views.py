import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.models import (
    Curso,
    Estudiante,
    Modulo,
    ProgresoEstudiante,
    SolicitudSoporte,
)
from core.certificados.models_certificados import Certificado
from core.analitica.models_extras import GrupoEstudiantes
from core.curso.drip_schedule import max_modulo_alcanzado
from .authz import requiere_portal_admin
from .curso_flujo_service import embudo_curso_portal
from .capabilities import (
    categorias_pqrs_portal,
    modulos_portal,
    portal_home_url,
    portal_solo_nat,
    requiere_modulo,
)
from .nat_documentos import crear_documento_nat, listar_documentos_nat
from .metricas_ejecutivas import detalle_estudiantes_learning, resumen_ejecutivo_portal
from .ranking_portal import ranking_portal
from .exports import (
    filas_reenganche_sin_modulo,
    respuesta_excel_avance_estudiantes,
    respuesta_excel_plantilla,
    validar_filtros_export,
)
from .gei_service import parse_filtros_gei
from .middleware import PORTAL_SESSION_KEY
from .utils import limpiar_numero_whatsapp, enviar_whatsapp_respuesta
from .dashboard_ops import (
    comparativa_periodos,
    narrativa_estado_programa,
    operacion_del_dia,
    resumen_dashboard_rapido,
)
from .timeline_service import timeline_organizacion
from .models import PortalFeedback, PortalUsuario
from .rag_curso_service import crear_documento_curso, listar_documentos_curso_org
from .tenancy import scoped_to_org


def _portal_org(request):
    if not getattr(request, 'portal_usuario', None):
        return None
    return request.portal_usuario.organizacion


def _estudiantes_org(org):
    return scoped_to_org(Estudiante.objects.all(), org).annotate(
        cursos_count=Count('progresos__curso', distinct=True),
    ).order_by('nombre')


def portal_login_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not getattr(request, 'portal_usuario', None):
            return redirect('/portal/login/')
        return view_func(request, *args, **kwargs)

    return wrapper


def _filtrar_pqrs_por_tipo_proyecto(queryset, org):
    categorias = categorias_pqrs_portal(org)
    if categorias is None:
        return queryset
    return queryset.filter(categoria__in=categorias)


def portal_login(request):
    if getattr(request, 'portal_usuario', None):
        org = request.portal_usuario.organizacion
        if request.portal_usuario.debe_cambiar_credenciales:
            return redirect('/portal/primer-acceso/')
        from .provision import destino_post_autenticacion
        return redirect(destino_post_autenticacion(request.portal_usuario))

    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        from portal.portal_auth import iniciar_sesion_portal, portal_usuario_de_user, puede_acceder_portal
        from .provision import destino_post_autenticacion

        pu = portal_usuario_de_user(user) if user else None
        if user and user.is_superuser:
            # Nunca degradar ni mezclar: superadmin solo en admin.*
            error = (
                'Esta cuenta es superadmin de eki. '
                'Entrá en admin.eki.technology — no uses esa contraseña en el portal.'
            )
        elif puede_acceder_portal(pu):
            iniciar_sesion_portal(request, pu)
            if pu.debe_cambiar_credenciales:
                return redirect('/portal/primer-acceso/')
            return redirect(destino_post_autenticacion(pu))
        else:
            error = 'Credenciales incorrectas o usuario sin acceso al portal.'
    return render(request, 'portal/login.html', {'error': error})


@portal_login_required
def portal_primer_acceso(request):
    """Obligatorio la primera vez: nombre + contraseña nueva."""
    from .forms_usuarios import PrimerAccesoPortalForm
    from .provision import completar_primer_acceso, destino_post_autenticacion

    pu = getattr(request, 'portal_usuario', None)
    if not pu:
        return redirect('/portal/login/')
    if not pu.debe_cambiar_credenciales:
        return redirect(destino_post_autenticacion(pu))

    error = None
    form = PrimerAccesoPortalForm(
        request.POST or None,
        initial={
            'first_name': pu.user.first_name,
            'last_name': pu.user.last_name,
        },
    )
    if request.method == 'POST' and form.is_valid():
        completar_primer_acceso(
            pu,
            first_name=form.cleaned_data['first_name'],
            last_name=form.cleaned_data.get('last_name', ''),
            password=form.cleaned_data['password1'],
        )
        pu.refresh_from_db()
        return redirect(destino_post_autenticacion(pu))
    elif request.method == 'POST':
        error = form.errors.as_text() or 'Revisa los datos.'

    return render(request, 'portal/primer_acceso.html', {
        'form': form,
        'error': error,
        'org': pu.organizacion,
        'username': pu.user.username,
    })


def portal_logout(request):
    request.session.pop(PORTAL_SESSION_KEY, None)
    return redirect('/portal/login/')


def _agentes_hub(org, mods: dict) -> list[dict]:
    """Tarjetas estilo AI Skills Toolbox — todos los agentes/herramientas del portal."""
    items: list[dict] = []
    if mods.get('nat'):
        items.append({
            'titulo': 'Agente Nat',
            'categoria': 'Comercial',
            'desc': 'Agrónoma IA en WhatsApp: catálogo, precios y conversaciones.',
            'url': '/portal/nat/',
            'tag': 'IA comercial',
            'tono': 'purple',
        })
    if mods.get('cursos'):
        items.extend([
            {
                'titulo': 'Calculadora de margen',
                'categoria': 'Finanzas',
                'desc': 'Costos, margen y simulación de precio para estudiantes.',
                'url': '/portal/margen/',
                'tag': 'Herramienta',
                'tono': 'green',
            },
            {
                'titulo': 'Centro de Éxito',
                'categoria': 'Retención',
                'desc': 'Riesgo, reenganche y agente de retención para coordinadores.',
                'url': '/portal/retencion/',
                'tag': 'IA predictiva',
                'tono': 'blue',
            },
            {
                'titulo': 'Conocimiento curso',
                'categoria': 'RAG',
                'desc': 'Documentos e IA por curso — base para Course Engine y PQRS.',
                'url': '/portal/conocimiento/',
                'tag': 'RAG',
                'tono': 'neutral',
            },
        ])
    if mods.get('gei'):
        items.append({
            'titulo': 'Inventario GEI',
            'categoria': 'Sostenibilidad',
            'desc': 'Fichas, formularios y emisiones de huella.',
            'url': '/portal/gei/',
            'tag': 'GEI',
            'tono': 'green',
        })
    return items




def _modulo_facilitador_ia(org):
    mods = modulos_portal(org)
    return mods.get('cursos') or mods.get('gei')


def _filtros_portal_cursos_grupos(org):
    """Cursos de la org y cursos generales de eki donde ya hay inscritos de esa org."""
    from django.db.models import Q

    inscritos = ProgresoEstudiante.objects.filter(estudiante__cliente=org).values('curso_id')
    cursos = Curso.objects.filter(
        Q(cliente=org, activo=True) | Q(pk__in=inscritos, cliente__isnull=True, activo=True)
    ).distinct().order_by('orden', 'nombre')
    grupos = GrupoEstudiantes.objects.filter(cliente=org, activo=True).order_by('nombre')
    return cursos, grupos


# Reexportes (R6): compatibilidad con `from portal.views import …`.
from .views_analitica import (  # noqa: E402,F401
    metricas_empresa,
    portal_analitica,
    portal_analitica_curso_inscritos,
    portal_analitica_cursos,
    portal_analitica_nps,
    portal_analitica_personas,
)
from .views_nat import (  # noqa: E402,F401
    portal_nat,
    portal_nat_documentos,
    portal_nat_ops,
    portal_nat_ops_export,
)
from .views_retencion import (  # noqa: E402,F401
    portal_retencion,
    portal_retencion_agente,
)
from .views_gei import (  # noqa: E402,F401
    portal_gei,
    portal_gei_detalle,
    portal_gei_exportar,
    portal_gei_formulario_editar,
    portal_gei_formularios,
    portal_gei_parametros,
    portal_gei_sandbox,
    portal_gei_sandbox_editar,
)
from .views_campanas import (  # noqa: E402,F401
    campana_detalle,
    campanas_lista,
)
from .views_pqrs import (  # noqa: E402,F401
    faq_organizacion_lista,
    pqrs_detalle,
    pqrs_lista,
)
from .views_cobertura import (  # noqa: E402,F401
    portal_cobertura,
    portal_cobertura_api,
    portal_cobertura_geojson,
    portal_cobertura_municipios_geojson,
)
from .views_catalogo import (  # noqa: E402,F401
    portal_catalogo,
    portal_catalogo_crear,
    portal_catalogo_editar,
    portal_catalogo_importar,
    portal_catalogo_plantilla,
    portal_margen,
    portal_precios,
    portal_precios_crear,
    portal_precios_editar,
)
from .views_estudiantes import (  # noqa: E402,F401
    estudiante_detalle,
    estudiantes,
    exportar_avance_excel,
    exportar_estudiantes_excel,
)
from .views_dashboard import dashboard  # noqa: E402,F401
from .views_cursos import (  # noqa: E402,F401
    PROGRAMAS_FABRICA,
    cursos_lista,
    portal_curso_agregar_modulo,
    portal_curso_crear_stub,
    portal_curso_flujo,
)
from .views_reportes import portal_reportes  # noqa: E402,F401
from .views_hubs import portal_configuracion, portal_soporte_hub  # noqa: E402,F401
from .views_gamificacion import portal_gamificacion  # noqa: E402,F401
from .views_conversaciones import (  # noqa: E402,F401
    portal_conversaciones,
    portal_timeline,
)
from .views_cuenta import (  # noqa: E402,F401
    perfil_organizacion,
    portal_empleabilidad,
    portal_feedback,
    portal_suscripcion,
    portal_usuarios,
    suscripcion_vencida,
)
from .views_conocimiento import portal_conocimiento  # noqa: E402,F401
from .biblioteca_vistas import (  # noqa: E402,F401
    portal_biblioteca,
    portal_biblioteca_crear,
    portal_biblioteca_editar,
    portal_biblioteca_reindexar,
    portal_biblioteca_reindexar_todo,
    portal_biblioteca_subida_masiva,
)
from .certificados_vistas import portal_certificados  # noqa: E402,F401

