"""Atajos extra para la command palette Unfold (Ctrl+K / Cmd+K)."""
from __future__ import annotations

from django.urls import reverse

from unfold.dataclasses import SearchResult

# Modelos ops seguros para búsqueda en command palette (evita escanear Aprende/GEI
# completo y errores 500 por modelos con search_fields rotos o tablas pesadas).
EKI_COMMAND_SEARCH_MODELS: tuple[str, ...] = (
    'core.Estudiante',
    'core.Cliente',
    'core.Curso',
    'core.Modulo',
    'core.CampanaMeta',
    'core.PlantillaMeta',
    'core.LineaWhatsapp',
    'core.AvisoModuloDisponible',
    'core.RecordatorioCurso',
    'core.ConfiguracionGlobal',
    'core.WhatsappLog',
    'core.EnvioLog',
    'core.Certificado',
    'core.PlantillaCertificado',
    'core.Plantilla',
    'core.SolicitudSoporte',
)


def eki_searchable_models(request) -> list[str]:
    """Lista acotada para UNFOLD['COMMAND']['search_models'] (callback Unfold)."""
    return list(EKI_COMMAND_SEARCH_MODELS)


def _result(title: str, description: str, link: str, icon: str = 'link') -> SearchResult:
    return SearchResult(title=title, description=description, link=link, icon=icon)


def _link_configuracion_global() -> str:
    from core.models import ConfiguracionGlobal

    cfg = ConfiguracionGlobal.get_solo()
    return reverse('admin:core_configuracionglobal_change', args=[cfg.pk])


def eki_command_search_callback(request, search_term: str) -> list[SearchResult]:
    """Teléfono, conversación, manual, triage WA y acciones ops frecuentes."""
    q = (search_term or '').strip().lower()
    if not q:
        return []

    out: list[SearchResult] = []

    # Atajos fijos (palabras clave) — Meta y mensajería primero
    shortcuts = [
        (('campaña', 'campanas', 'campana', 'campana meta', 'campaña meta'), _result(
            'Campañas Meta',
            'Lanzamientos WhatsApp Cloud API (producto)',
            reverse('admin:core_campanameta_changelist'),
            'campaign',
        )),
        (('campana twilio', 'campaña twilio', 'campanas twilio'), _result(
            'Campañas Twilio (legado)',
            'Twilio, ya no se lanza',
            reverse('admin:core_campana_changelist'),
            'history',
        )),
        (('plantilla', 'plantillas', 'plantilla meta', 'plantillas meta'), _result(
            'Plantillas Meta',
            'Alta y aprobación en Meta Cloud API',
            reverse('admin:core_plantillameta_changelist'),
            'description',
        )),
        (('aviso', 'avisos', 'aviso modulo', 'aviso módulo'), _result(
            'Avisos de módulo',
            'Aviso cuando un módulo queda disponible',
            reverse('admin:core_avisomodulodisponible_changelist'),
            'notifications',
        )),
        (('recordatorio', 'recordatorios', 'recordatorio curso'), _result(
            'Recordatorios de curso',
            'Plantillas programadas de reenganche por curso',
            reverse('admin:core_recordatoriocurso_changelist'),
            'schedule',
        )),
        (('configuración', 'configuracion', 'config global', 'configuracion global'), _result(
            'Configuración global',
            'Singleton: diploma Meta, línea 3 y ajustes del servidor',
            _link_configuracion_global(),
            'settings',
        )),
        (('linea', 'lineas', 'línea', 'líneas', 'estado lineas', 'estado líneas'), _result(
            'Estado de líneas',
            'Lectura de variables · phone id y WABA en entorno',
            '/admin/lineas/',
            'router',
        )),
        (('linea whatsapp', 'línea whatsapp', 'lineas whatsapp', 'lineas en base'), _result(
            'Líneas en base',
            'Alta LineaWhatsapp (EKI_LINEAS_BD_ENABLED define si manda)',
            reverse('admin:core_lineawhatsapp_changelist'),
            'phone_android',
        )),
        (('manual', 'instrucciones', 'ayuda', 'guia', 'guía'), _result(
            'Manual operativo',
            'Guías rápidas del admin eki',
            '/admin/instrucciones/',
            'menu_book',
        )),
        (('conversacion', 'conversaciones', 'inbox', 'chat wa'), _result(
            'Conversaciones WhatsApp',
            'Inbox staff · filtro por org',
            '/admin/conversaciones/',
            'forum',
        )),
        (('fallido', 'fallidos', 'envio fallido'), _result(
            'Envíos fallidos (7 días)',
            'EnvioLog con estado FALLIDO',
            '/admin/core/enviolog/?estado__exact=FALLIDO',
            'error',
        )),
        (('63019', '63021', 'media twilio'), _result(
            'WhatsappLog · error media',
            'Filtro código Twilio 63019',
            '/admin/core/whatsapplog/?codigo_twilio=63019',
            'bug_report',
        )),
        (('certificado', 'certificados', 'diploma'), _result(
            'Envío certificados',
            'Masivo por org y curso',
            '/admin/envio-certificados/',
            'verified',
        )),
        (('sin progreso', 'progreso cero'), _result(
            'Estudiantes sin progreso',
            'Activos sin inscripción/avance',
            '/admin/core/estudiante/?eki_progreso=sin',
            'person_off',
        )),
        (('infra', 'salud', 'celery', 'health'), _result(
            'Monitor infra',
            'Salud EB, Celery, S3',
            '/admin/infra/',
            'monitor_heart',
        )),
        (('push', 'push recordatorio', 'reenganche push'), _result(
            'Push recordatorios',
            'Reenganche masivo sin reiniciar curso',
            '/admin/push-estudiantes/',
            'notifications_active',
        )),
        (('calendario', 'campana hoy'), _result(
            'Calendario campañas',
            'Programación de envíos',
            '/admin/calendario/',
            'event',
        )),
        (('borrador', 'borradores', 'modulo borrador', 'módulo borrador'), _result(
            'Módulos borrador (WA)',
            'Sin publicado_wa · revisar antes de campaña',
            '/admin/core/modulo/?publicado_wa__exact=0',
            'draft',
        )),
        (('publicar', 'publicacion wa', 'publicación wa'), _result(
            'Publicación WA · manual',
            'Guía §Publicación WA en Manual operativo',
            '/admin/instrucciones/#publicacion-wa',
            'publish',
        )),
        (('cobertura', 'mapa cobertura'), _result(
            'Mapa de cobertura',
            'Estudiantes con ubicación en mapa',
            '/admin/cobertura/',
            'map',
        )),
        (('centro exito', 'centro éxito', 'retencion', 'retención', 'abandono'), _result(
            'Centro de Éxito (abandono)',
            'Riesgo pedagógico · no es conservación Ley 1581',
            '/admin/dashboard/?tab=retencion',
            'trending_up',
        )),
        (('conservacion', 'conservación', 'ley 1581', 'habeas datos logs'), _result(
            'Conservación de datos (guía)',
            'Plazos de logs · pantalla producto aún no existe',
            '/admin/instrucciones/#conservacion-datos',
            'policy',
        )),
        (('entregas', 'outbox', 'bandeja entrega', 'inciertos'), _result(
            'Entregas / colas (pendiente)',
            'Bandeja y OutboxEnvio sin pantalla admin · ver Manual',
            '/admin/instrucciones/#conservacion-datos',
            'inventory_2',
        )),
    ]
    for keys, item in shortcuts:
        if any(k in q for k in keys):
            out.append(item)

    # Teléfono → conversación + estudiante
    digits = ''.join(c for c in q if c.isdigit())
    if len(digits) >= 7:
        from core.models import Estudiante, WhatsappLog
        from core.canal.utils_telefono import normalizar_telefono

        tel = normalizar_telefono(digits) or digits
        est = (
            Estudiante.objects.filter(telefono__icontains=digits[-10:])
            .select_related('cliente')
            .first()
        )
        if est:
            out.append(_result(
                f'Estudiante · {est.nombre}',
                est.telefono or tel,
                reverse('admin:core_estudiante_change', args=[est.pk]),
                'person',
            ))
        conv_url = f'/admin/conversaciones/?telefono={tel}'
        out.append(_result(
            f'Conversación · …{tel[-4:]}',
            'Abrir inbox WhatsApp',
            conv_url,
            'chat',
        ))
        if WhatsappLog.objects.filter(telefono__icontains=digits[-8:]).exists():
            out.append(_result(
                'WhatsappLog (teléfono)',
                'Auditoría de mensajes',
                f'/admin/core/whatsapplog/?q={digits}',
                'history',
            ))

    # Nombre / cédula estudiante (consulta corta)
    if len(q) >= 3 and not q.isdigit():
        from core.models import Estudiante

        for est in (
            Estudiante.objects.filter(activo=True)
            .filter(nombre__icontains=q)
            .select_related('cliente')[:5]
        ):
            org = est.cliente.nombre if est.cliente_id else 'Sin org'
            out.append(_result(
                est.nombre,
                f'{org} · {est.telefono or "sin tel"}',
                reverse('admin:core_estudiante_change', args=[est.pk]),
                'person',
            ))
        for est in Estudiante.objects.filter(cedula__icontains=q)[:3]:
            out.append(_result(
                f'{est.nombre} ({est.cedula})',
                'Por documento',
                reverse('admin:core_estudiante_change', args=[est.pk]),
                'badge',
            ))

    # Campaña Meta / curso por nombre
    if len(q) >= 3:
        from core.models import CampanaMeta, Curso

        for camp in CampanaMeta.objects.filter(nombre__icontains=q).select_related('cliente')[:4]:
            out.append(_result(
                f'Campaña Meta · {camp.nombre}',
                camp.cliente.nombre if camp.cliente_id else 'Sin org',
                reverse('admin:core_campanameta_change', args=[camp.pk]),
                'campaign',
            ))
        for curso in Curso.objects.filter(nombre__icontains=q).select_related('cliente')[:4]:
            out.append(_result(
                f'Curso · {curso.nombre}',
                curso.cliente.nombre if curso.cliente_id else 'General',
                reverse('admin:core_curso_change', args=[curso.pk]),
                'school',
            ))

    # Dedupe by link
    seen: set[str] = set()
    unique: list[SearchResult] = []
    for item in out:
        if item.link in seen:
            continue
        seen.add(item.link)
        unique.append(item)
    return unique[:24]