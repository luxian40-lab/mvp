"""Listado admin: etiquetas chat, filtros y resúmenes (R6)."""
from datetime import timedelta

from django import forms
from django.db.models import Count, Q

from core.admin._common import *  # noqa: F401,F403
from core.admin.estudiantes_crm import (
    _ESTADO_TEXTO,
    filtrar_estado_crm,
    filtrar_sin_avanzar,
    firma_nota,
)
from unfold.forms import BaseDialogForm


# Estado del chat (máquina WhatsApp). No incluye avance de curso.
_ESTADO_CHAT_GRUPOS = (
    ('activo', 'Activo', ('ACTIVO',)),
    ('habeas', 'Habeas', ('ESPERANDO_HABEAS_DATA',)),
    ('cedula', 'Cédula', ('ESPERANDO_CEDULA',)),
    ('datos', 'Datos', (
        'CONFIRMANDO_DATOS',
        'ESPERANDO_AYUDA_MODIFICAR',
        'ESPERANDO_CORRECCION_DATOS',
    )),
    ('finalizado', 'Finalizado', ('curso_finalizado', 'completado')),
)
_ESTADO_CHAT_POR_CODIGO = {
    codigo: (etiqueta, slug)
    for slug, etiqueta, codigos in _ESTADO_CHAT_GRUPOS
    for codigo in codigos
}
_ESTADO_CHAT_CODIGOS_NOMBRADOS = frozenset(_ESTADO_CHAT_POR_CODIGO)


def etiqueta_estado_chat(codigo):
    """Etiqueta corta del chat. El curso completado no entra aquí."""
    return _ESTADO_CHAT_POR_CODIGO.get((codigo or '').strip(), ('Onboarding', 'onboarding'))


def _phone_id_corto(phone_id):
    """Últimos dígitos del phone id de Meta para el listado."""
    raw = (phone_id or '').strip()
    if not raw:
        return '—'
    if len(raw) <= 10:
        return raw
    return f'…{raw[-8:]}'


def _clave_progreso(progreso):
    avance = progreso.fecha_ultimo_avance
    inicio = getattr(progreso, 'fecha_inicio', None)
    return (avance is not None, avance or inicio, progreso.pk or 0)


def elegir_progreso_lista(progresos, curso_filter=''):
    """Un curso visible y cuántos quedan fuera. El filtro de curso manda."""
    progresos = list(progresos)
    filtro = (curso_filter or '').strip()
    if filtro == 'sin_curso' or not progresos:
        return None, 0
    if filtro.isdigit():
        cid = int(filtro)
        match = next((p for p in progresos if p.curso_id == cid), None)
        if match is None:
            return None, 0
        return match, max(len(progresos) - 1, 0)
    ordenados = sorted(progresos, key=_clave_progreso, reverse=True)
    return ordenados[0], max(len(ordenados) - 1, 0)


def detalle_progreso(progreso):
    """Posición de hoy en el curso: módulo n/N, o Completado."""
    if progreso.completado:
        return 'Completado'
    mod = getattr(progreso, 'modulo_actual', None)
    n_mods = getattr(progreso, '_n_mods', None)
    if n_mods is None and getattr(progreso, 'curso_id', None):
        n_mods = progreso.curso.modulos.count()
    if mod is not None and mod.numero is not None and n_mods:
        return f'Mód. {mod.numero}/{n_mods}'
    if mod is not None and mod.numero is not None:
        return f'Mód. {mod.numero}'
    return 'Sin iniciar'


def ordenes_studio(estudiante):
    """Órdenes de la CuentaAula. Vacío si no hay compra. No crea filas."""
    from core.puentes import CuentaAula, OrdenStudio

    cuenta = CuentaAula.objects.filter(estudiante=estudiante).first()
    if cuenta is None:
        return []
    ordenes = (
        OrdenStudio.objects.filter(cuenta=cuenta)
        .prefetch_related('items__curso')
        .order_by('-creado')[:8]
    )
    filas = []
    for orden in ordenes:
        cursos = ', '.join(
            item.curso.nombre for item in orden.items.all() if item.curso_id
        ) or '—'
        monto = f'{int(orden.monto_cop):,}'.replace(',', '.')
        filas.append({
            'estado': orden.get_estado_display(),
            'monto': monto,
            'referencia': orden.wompi_referencia,
            'cursos': cursos,
        })
    return filas


def resumen_estudiantes(qs):
    """Reparto con organización / sin organización sobre el queryset ya filtrado."""
    agg = qs.aggregate(
        total=Count('pk', distinct=True),
        con_org=Count('pk', filter=Q(cliente__isnull=False), distinct=True),
    )
    total = agg['total'] or 0
    con_org = agg['con_org'] or 0
    return {
        'total': total,
        'con_org': con_org,
        'sin_org': total - con_org,
        'ayuda': (
            'Con organización = tiene cliente. '
            'Sin organización = B2C (eki Studio). '
            'Estas cifras respetan la búsqueda y los filtros activos.'
        ),
    }


class TipoOrganizacionEstudianteFilter(admin.SimpleListFilter):
    title = 'Tipo'
    parameter_name = 'eki_tipo'

    def lookups(self, request, model_admin):
        return (
            ('con_org', 'Con organización'),
            ('b2c', 'B2C (sin organización)'),
        )

    def queryset(self, request, queryset):
        if self.value() == 'con_org':
            return queryset.filter(cliente__isnull=False)
        if self.value() == 'b2c':
            return queryset.filter(cliente__isnull=True)
        return queryset


class EstadoChatEstudianteFilter(admin.SimpleListFilter):
    title = 'Estado del chat'
    parameter_name = 'eki_estado_chat'

    def lookups(self, request, model_admin):
        opciones = [(slug, etiqueta) for slug, etiqueta, _codigos in _ESTADO_CHAT_GRUPOS]
        opciones.append(('onboarding', 'Onboarding'))
        return opciones

    def queryset(self, request, queryset):
        valor = self.value()
        if not valor:
            return queryset
        if valor == 'onboarding':
            return queryset.exclude(estado_chat__in=_ESTADO_CHAT_CODIGOS_NOMBRADOS)
        codigos = next(
            (grupo for slug, _etiqueta, grupo in _ESTADO_CHAT_GRUPOS if slug == valor),
            None,
        )
        if not codigos:
            return queryset
        return queryset.filter(estado_chat__in=codigos)


class NotaEquipoForm(BaseDialogForm):
    texto = forms.CharField(
        label='Nota',
        max_length=2000,
        widget=forms.Textarea(attrs={'rows': 4}),
    )


def _html_nota(obj):
    texto = (getattr(obj, '_nota_texto', None) or '').strip()
    if not texto:
        return ''
    if len(texto) > 160:
        texto = texto[:157].rstrip() + '…'
    firma = firma_nota(
        getattr(obj, '_nota_nombre', None),
        getattr(obj, '_nota_apellido', None),
        getattr(obj, '_nota_usuario', None),
    )
    if firma:
        return format_html(
            '<span class="eki-crm-nota">{}<span class="eki-crm-nota-autor">{}</span></span>',
            texto,
            firma,
        )
    return format_html('<span class="eki-crm-nota">{}</span>', texto)


class EstadoCrmEstudianteFilter(admin.SimpleListFilter):
    """Localiza en la tabla el mismo estado que muestra el chip del panel."""
    title = 'Estado'
    parameter_name = 'eki_crm_estado'

    def lookups(self, request, model_admin):
        return list(_ESTADO_TEXTO.items())

    def queryset(self, request, queryset):
        valor = self.value()
        if valor not in _ESTADO_TEXTO:
            return queryset
        return filtrar_estado_crm(queryset, valor, request.GET.get('curso'))


class SinAvanzarEstudianteFilter(admin.SimpleListFilter):
    """Más de 14 días sin avance de módulo, y sin haber completado."""
    title = 'Sin avanzar'
    parameter_name = 'eki_sin_avanzar'

    def lookups(self, request, model_admin):
        return (('1', 'Más de 14 días'),)

    def queryset(self, request, queryset):
        if self.value() != '1':
            return queryset
        return filtrar_sin_avanzar(queryset, request.GET.get('curso'))


def clasificar_estudiantes_ventana_meta_24h(estudiantes):
    """Clasifica destinatarios según último WhatsappLog INCOMING y ventana Meta de 24 h."""
    from datetime import timedelta

    hace_24h = timezone.now() - timedelta(hours=24)
    activos = []
    inactivos = []
    sin_interaccion = []
    for estudiante in estudiantes:
        ultimo_incoming = (
            WhatsappLog.objects.filter(estudiante=estudiante, tipo='INCOMING')
            .order_by('-fecha')
            .first()
        )
        if ultimo_incoming:
            fila = {
                'estudiante': estudiante,
                'ultima_interaccion': ultimo_incoming.fecha,
                'hace': timezone.now() - ultimo_incoming.fecha,
            }
            if ultimo_incoming.fecha >= hace_24h:
                activos.append(fila)
            else:
                inactivos.append(fila)
        else:
            sin_interaccion.append(estudiante)
    return activos, inactivos, sin_interaccion


