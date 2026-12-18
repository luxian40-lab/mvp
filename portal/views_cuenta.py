"""Usuarios, empleabilidad, suscripción, perfil y feedback (extracto R6)."""
from __future__ import annotations

import logging

from django.conf import settings
from django.shortcuts import redirect, render

logger = logging.getLogger(__name__)

from .authz import requiere_portal_admin
from .capabilities import requiere_modulo
from .models import PortalFeedback, PortalUsuario
from .utils import limpiar_numero_whatsapp
from .vistas_base import _portal_org, portal_login_required


@portal_login_required
@requiere_portal_admin
def portal_usuarios(request):
    """Solo consulta: eki aprovisiona cupos/usuarios desde Django admin."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    from .provision import cupos_restantes, cupos_totales, cupos_usados

    usuarios = PortalUsuario.objects.filter(organizacion=org).select_related('user').order_by('user__username')
    return render(request, 'portal/usuarios.html', {
        'org': org,
        'usuarios': usuarios,
        'cupos_usados': cupos_usados(org),
        'cupos_totales': cupos_totales(org),
        'cupos_restantes': cupos_restantes(org),
    })

@portal_login_required
@requiere_modulo('empleabilidad')
def portal_empleabilidad(request):
    """KPIs de exploración territorial: retención, misiones y oportunidades georef."""
    from .empleabilidad_metricas import resumen_empleabilidad_portal

    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    resumen = resumen_empleabilidad_portal(org)
    return render(request, 'portal/empleabilidad.html', {
        'org': org,
        'resumen': resumen,
    })

def suscripcion_vencida(request):
    whatsapp_soporte = limpiar_numero_whatsapp(
        getattr(settings, 'TWILIO_WHATSAPP_NUMBER', '')
        or getattr(settings, 'TWILIO_PHONE_NUMBER', '')
    )
    return render(request, 'portal/suscripcion_vencida.html', {
        'whatsapp_soporte': whatsapp_soporte,
    })


@portal_login_required
def portal_suscripcion(request):
    """Estado de suscripción, vencimiento y cupos (producto cerrado)."""
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')
    from .provision import cupos_restantes, cupos_totales, cupos_usados
    from datetime import date

    hoy = date.today()
    fin = org.fecha_fin_suscripcion
    dias = None
    if fin:
        dias = (fin - hoy).days
    whatsapp_soporte = limpiar_numero_whatsapp(
        getattr(settings, 'PORTAL_WHATSAPP_SOPORTE', '')
        or getattr(settings, 'TWILIO_PHONE_NUMBER', '')
        or '573103844274'
    )
    media_ops = None
    try:
        from core.curso.media_entrega import metricas_media_cliente
        media_ops = metricas_media_cliente(org, dias=30)
    except Exception:
        logger.exception('portal_suscripcion_media')
        media_ops = None

    return render(request, 'portal/suscripcion.html', {
        'org': org,
        'suscripcion_activa': org.suscripcion_activa,
        'fecha_inicio': org.fecha_inicio_suscripcion,
        'fecha_fin': fin,
        'dias_restantes': dias,
        'cupos_usados': cupos_usados(org),
        'cupos_totales': cupos_totales(org),
        'cupos_restantes': cupos_restantes(org),
        'whatsapp_soporte': whatsapp_soporte,
        'media_ops': media_ops,
    })

@portal_login_required
def perfil_organizacion(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    puede_editar = request.portal_usuario.rol == 'admin'
    mensaje_ok = None
    mensaje_error = None

    if request.method == 'POST' and puede_editar:
        from .utils import guardar_logo_organizacion, guardar_wallpaper_aula

        org.portal_subtitulo = (request.POST.get('portal_subtitulo') or '').strip()[:200]
        logo_url_manual = (request.POST.get('logo_url') or '').strip()
        wallpaper_url_manual = (request.POST.get('wallpaper_aula_url') or '').strip()
        archivo = request.FILES.get('logo_archivo')
        wallpaper_archivo = request.FILES.get('wallpaper_archivo')
        quitar_wallpaper = (request.POST.get('quitar_wallpaper') or '').strip() == '1'

        update_fields = ['logo_url', 'portal_subtitulo', 'wallpaper_aula_url']
        try:
            if archivo:
                org.logo_url = guardar_logo_organizacion(archivo, org.pk)
            elif logo_url_manual:
                org.logo_url = logo_url_manual
            if quitar_wallpaper:
                org.wallpaper_aula_url = ''
            elif wallpaper_archivo:
                org.wallpaper_aula_url = guardar_wallpaper_aula(wallpaper_archivo, org.pk)
            elif wallpaper_url_manual:
                org.wallpaper_aula_url = wallpaper_url_manual
            org.save(update_fields=update_fields)
            mensaje_ok = 'Perfil de la organización actualizado.'
        except ValueError as exc:
            mensaje_error = str(exc)
        except Exception:
            logger.exception('portal_perfil_branding')
            mensaje_error = 'No se pudo guardar el branding. Intente de nuevo o use una URL.'

    elif request.method == 'POST' and not puede_editar:
        mensaje_error = 'Solo los administradores del portal pueden editar el perfil.'

    from .branding import branding_portal_completo, pasos_branding

    return render(request, 'portal/perfil.html', {
        'org': org,
        'puede_editar': puede_editar,
        'mensaje_ok': mensaje_ok,
        'mensaje_error': mensaje_error,
        'branding_completo': branding_portal_completo(org),
        'branding_pasos': pasos_branding(org),
    })

@portal_login_required
def portal_feedback(request):
    org = _portal_org(request)
    if not org:
        return redirect('/portal/login/')

    ok = False
    if request.method == 'POST':
        mensaje = (request.POST.get('mensaje') or '').strip()
        categoria = request.POST.get('categoria') or 'mejora'
        if mensaje:
            PortalFeedback.objects.create(
                organizacion=org,
                usuario=request.portal_usuario.user,
                categoria=categoria,
                mensaje=mensaje,
            )
            return redirect('/portal/feedback/?enviado=1')
    if request.GET.get('enviado'):
        ok = True

    return render(request, 'portal/feedback.html', {
        'org': org,
        'ok': ok,
        'categorias': PortalFeedback.CATEGORIA_CHOICES,
    })
