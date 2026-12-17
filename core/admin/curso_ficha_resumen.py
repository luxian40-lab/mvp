"""Campos de solo lectura de la ficha del curso (extracto R6, solo movimiento)."""
from core.admin._common import *  # noqa: F401,F403


class CursoFichaResumenMixin:
    def tope_whatsapp_resumen(self, obj):
        from core.curso.modulo_publicacion import resumen_tope_avance_wa

        if not obj or not obj.pk:
            return 'Guarde el curso y cree módulos para ver el tope WA.'
        info = resumen_tope_avance_wa(obj)
        return format_html(
            '<div style="padding:10px 12px;background:#f5f5f5;border-radius:8px;'
            'border-left:4px solid #9A6CAC;max-width:40rem;">{}</div>',
            info.get('texto_admin') or '',
        )
    tope_whatsapp_resumen.short_description = 'Hasta dónde llega WhatsApp'

    @admin.display(description='Constructor')
    def constructor_oficial_enlace(self, obj):
        from django.urls import reverse

        from core.cursos.constructor.servicio import constructor_activo

        if not obj or not obj.pk:
            return 'Guarde el curso para abrir el constructor.'
        if not constructor_activo():
            return mark_safe(
                '<span style="color:#6b6575;">Flag '
                '<code>EKI_CONSTRUCTOR_CURSOS</code> apagado.</span>'
            )
        url = reverse('admin:core_curso_constructor', args=[obj.pk])
        return format_html(
            '<p style="margin:0 0 0.35rem;"><a class="button default" href="{}" '
            'style="font-weight:700;">Constructor oficial (recomendado)</a></p>'
            '<p style="margin:0;color:#6b6575;font-size:0.88rem;">'
            'Camino Bloque 5: módulos, bloques y mensajes.</p>',
            url,
        )

    @admin.display(description='Versión publicada y cohorte')
    def version_en_curso_resumen(self, obj):
        from core.cursos.autoria.servicio import (
            conteo_progresos_por_version,
            versiones_activas,
        )

        if not obj or not obj.pk:
            return '—'
        flag = 'prendido' if versiones_activas() else 'apagado'
        vp = obj.version_publicada
        if vp is None:
            return f'Sin versión publicada (flag {flag}).'
        from core.models import CursoVersion

        filas = conteo_progresos_por_version(obj)
        numeros = {
            v.id: v.numero
            for v in CursoVersion.objects.filter(curso=obj).only('id', 'numero')
        }
        partes = []
        for fila in filas:
            vid = fila['curso_version_id']
            if vid is None:
                etiqueta = 'sin versión'
            elif vid == vp.id:
                etiqueta = f'v{vp.numero} (publicada)'
            else:
                etiqueta = f'v{numeros.get(vid, vid)}'
            partes.append(f'{etiqueta}: {fila["n"]}')
        detalle = '; '.join(partes) if partes else 'nadie activo'
        return f'Publicada v{vp.numero}. Activos → {detalle}. Flag {flag}.'
