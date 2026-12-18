"""PQRS y FAQ del portal cliente (extracto R6)."""
from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from core.models import SolicitudSoporte

from .vistas_base import _filtrar_pqrs_por_tipo_proyecto, _portal_org, portal_login_required


@portal_login_required
def pqrs_lista(request):
    from datetime import timedelta

    from django.db.models import Case, IntegerField, Value, When
    from django.utils import timezone

    from portal.dashboard_ops import PQRS_URGENTE_HORAS

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    ahora = timezone.now()
    umbral_urgente = ahora - timedelta(hours=PQRS_URGENTE_HORAS)

    pqrs = SolicitudSoporte.objects.filter(
        estudiante__cliente=org,
    ).select_related('estudiante')
    pqrs = _filtrar_pqrs_por_tipo_proyecto(pqrs, org)

    estado = request.GET.get('estado', '')
    if estado == 'urgente':
        pqrs = pqrs.filter(estado='pendiente', fecha_solicitud__lte=umbral_urgente)
    elif estado:
        pqrs = pqrs.filter(estado=estado)

    # Next best action: pendientes/en atención primero; dentro, los más viejos primero.
    pqrs = pqrs.annotate(
        _prio=Case(
            When(estado='pendiente', then=Value(0)),
            When(estado='en_atencion', then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        ),
    ).order_by('_prio', 'fecha_solicitud')

    filas = []
    for item in pqrs[:200]:
        delta = ahora - item.fecha_solicitud if item.fecha_solicitud else timedelta(0)
        horas = max(0, int(delta.total_seconds() // 3600))
        es_urgente = (
            item.estado == 'pendiente'
            and item.fecha_solicitud is not None
            and item.fecha_solicitud <= umbral_urgente
        )
        filas.append({
            'item': item,
            'horas_espera': horas,
            'es_urgente': es_urgente,
        })

    base_pend = _filtrar_pqrs_por_tipo_proyecto(
        SolicitudSoporte.objects.filter(estudiante__cliente=org, estado='pendiente'),
        org,
    )
    total_pendientes = base_pend.count()
    total_urgentes = base_pend.filter(fecha_solicitud__lte=umbral_urgente).count()

    return render(request, 'portal/pqrs_lista.html', {
        'org': org,
        'pqrs_filas': filas,
        'estado_filtro': estado,
        'total_pendientes': total_pendientes,
        'total_urgentes': total_urgentes,
        'pqrs_urgente_horas': PQRS_URGENTE_HORAS,
    })


@portal_login_required
def pqrs_detalle(request, pqrs_id):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    base_queryset = _filtrar_pqrs_por_tipo_proyecto(
        SolicitudSoporte.objects.filter(estudiante__cliente=org),
        org,
    )
    pqrs = get_object_or_404(
        base_queryset.select_related('estudiante', 'respondido_por'),
        id=pqrs_id,
    )
    puede_responder = request.portal_usuario.rol == 'admin'
    error_envio = None

    if request.method == 'POST' and puede_responder and pqrs.estado not in ('resuelta', 'cerrada'):
        respuesta = request.POST.get('respuesta', '').strip()
        if respuesta:
            from core.agentes.pqrs_respuesta import aplicar_respuesta_pqrs

            ok, error_envio = aplicar_respuesta_pqrs(
                pqrs,
                respuesta,
                request.portal_usuario.user,
            )
            if ok:
                return redirect('/portal/pqrs/')
            if not error_envio:
                error_envio = 'No pudimos enviar la respuesta por WhatsApp. Intenta nuevamente.'

    return render(request, 'portal/pqrs_detalle.html', {
        'org': org,
        'pqrs': pqrs,
        'puede_responder': puede_responder,
        'error_envio': error_envio,
    })


@portal_login_required
def faq_organizacion_lista(request):
    """FAQ institucionales del cliente para el agente PQRS (no contenido del curso)."""
    from core.models import FaqOrganizacion

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_editar = request.portal_usuario.rol == 'admin'
    faqs = FaqOrganizacion.objects.filter(cliente=org).order_by('orden', 'pregunta')

    if request.method == 'POST' and puede_editar:
        accion = (request.POST.get('accion') or '').strip()
        if accion == 'crear':
            pregunta = (request.POST.get('pregunta') or '').strip()[:300]
            respuesta = (request.POST.get('respuesta') or '').strip()
            claves = (request.POST.get('palabras_clave') or '').strip()[:400]
            if pregunta and respuesta:
                FaqOrganizacion.objects.create(
                    cliente=org,
                    pregunta=pregunta,
                    respuesta=respuesta,
                    palabras_clave=claves,
                )
                messages.success(request, 'FAQ guardada. El agente PQRS ya puede usarla.')
            else:
                messages.error(request, 'Indique pregunta y respuesta.')
        elif accion == 'toggle':
            faq = get_object_or_404(FaqOrganizacion, pk=request.POST.get('faq_id'), cliente=org)
            faq.activo = not faq.activo
            faq.save(update_fields=['activo', 'fecha_actualizacion'])
            messages.success(request, 'FAQ actualizada.')
        elif accion == 'eliminar':
            faq = get_object_or_404(FaqOrganizacion, pk=request.POST.get('faq_id'), cliente=org)
            faq.delete()
            messages.success(request, 'FAQ eliminada.')
        return redirect('portal_faq_organizacion')

    return render(request, 'portal/faq_organizacion.html', {
        'org': org,
        'faqs': faqs,
        'puede_editar': puede_editar,
        'contacto_preview': org.contacto_soporte_texto
        or 'Complete contacto/email/WhatsApp en Perfil de empresa.',
    })
