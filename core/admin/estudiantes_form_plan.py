"""Formulario admin y plan persona (R6 desde estudiantes.py)."""
from django import forms
from django.db.models import Q

from core.admin._common import *  # noqa: F401,F403
from core.canal.planes_linea import PLAN_CHOICES


class CursoInscribirChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        org = obj.cliente.nombre if getattr(obj, 'cliente_id', None) else 'General'
        modo = 'Clases · Aprende' if obj.es_modo_clases() else 'Módulos · WhatsApp'
        return f'{obj.nombre}  —  {org} ({modo})'


class EstudianteAdminForm(forms.ModelForm):
    """Alta/edición: permite elegir curso(s) a inscribir sin pasar por Excel."""

    cursos_a_inscribir = CursoInscribirChoiceField(
        queryset=Curso.objects.none(),
        required=False,
        label='Inscribir en curso(s)',
        help_text=(
            'Opcional. Al guardar se crea el progreso. '
            'Si eligió Cliente, se listan sobre todo los cursos de esa org.'
        ),
        widget=forms.CheckboxSelectMultiple,
    )
    plan_persona = forms.ChoiceField(
        required=False,
        label='Plan de esta persona',
        choices=[('', 'El del grupo o la organización')] + list(PLAN_CHOICES),
        help_text=(
            'OP1, OP2 u OP3 solo para esta persona. '
            'Vacío sigue el plan del grupo y, si el grupo no tiene, el de la organización.'
        ),
    )

    class Meta:
        model = Estudiante
        fields = (
            'tipo_documento', 'cedula', 'nombre', 'telefono', 'cliente', 'activo',
            'municipio', 'departamento', 'ubicacion_detalle', 'genero', 'edad', 'rango_edad',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = (
            Curso.objects.filter(activo=True)
            .select_related('cliente')
            .order_by('cliente__nombre', 'nombre')
        )
        cliente_id = None
        if self.data.get('cliente'):
            try:
                cliente_id = int(self.data.get('cliente'))
            except (TypeError, ValueError):
                cliente_id = None
        elif self.instance and self.instance.pk and self.instance.cliente_id:
            cliente_id = self.instance.cliente_id
        if cliente_id:
            qs = qs.filter(Q(cliente_id=cliente_id) | Q(cliente__isnull=True))
        if self.instance and self.instance.pk:
            ya = ProgresoEstudiante.objects.filter(
                estudiante=self.instance,
            ).values_list('curso_id', flat=True)
            qs = qs.exclude(pk__in=ya)
            self.fields['cursos_a_inscribir'].help_text = (
                'Marque cursos nuevos. Los ya inscritos aparecen en la lista de abajo.'
            )
        self.fields['cursos_a_inscribir'].queryset = qs
        if not self.is_bound and self.instance and self.instance.pk:
            self.fields['plan_persona'].initial = plan_persona_actual(self.instance.telefono)

    def clean(self):
        cleaned = super().clean()
        plan = (cleaned.get('plan_persona') or '').strip()
        if plan and not _telefono_plan(cleaned.get('telefono') or ''):
            self.add_error(
                'plan_persona',
                'Para elegir un plan hace falta el teléfono de WhatsApp.',
            )
        return cleaned


def _telefono_plan(telefono: str) -> str:
    from core.agentes.nati import normalizar_telefono_whatsapp

    return normalizar_telefono_whatsapp(telefono or '')


def plan_persona_actual(telefono: str) -> str:
    from core.models import SandboxCanalSesion

    tel = _telefono_plan(telefono)
    if not tel:
        return ''
    return (
        SandboxCanalSesion.objects.filter(telefono=tel)
        .exclude(plan='')
        .values_list('plan', flat=True)
        .first()
        or ''
    )


def guardar_plan_persona(estudiante, clave: str, telefono_anterior: str = '') -> None:
    """Escribe el plan de esta persona. Vacío vuelve al grupo o a la organización."""
    from core.models import SandboxCanalSesion

    nuevo = _telefono_plan(getattr(estudiante, 'telefono', '') or '')
    viejo = _telefono_plan(telefono_anterior or '')
    clave = (clave or '').strip()
    if viejo and viejo != nuevo:
        SandboxCanalSesion.objects.filter(telefono=viejo).update(plan='')
    if not nuevo:
        return
    if not clave:
        SandboxCanalSesion.objects.filter(telefono=nuevo).update(plan='')
        return
    actualizadas = SandboxCanalSesion.objects.filter(telefono=nuevo).update(plan=clave)
    if not actualizadas:
        from core.canal.sandbox_canal import sandbox_phone_id

        SandboxCanalSesion.objects.create(
            telefono=nuevo,
            phone_id=sandbox_phone_id(),
            plan=clave,
            modo='menu',
        )


def etiquetas_plan_pagina(estudiantes) -> dict:
    """OP visible en el listado: persona, si no grupo, si no organización."""
    from datetime import date

    from django.db.models import Q

    from core.models import SandboxCanalSesion
    from core.analitica.models_extras import GrupoEstudiantes

    cortas = {
        'curso_asesor': 'OP1',
        'dos_cursos': 'OP2',
        'asesor_60': 'OP3',
    }
    filas = list(estudiantes)
    tels = {est.pk: _telefono_plan(est.telefono or '') for est in filas}
    sesiones = {}
    numeros = {tel for tel in tels.values() if tel}
    if numeros:
        sesiones = dict(
            SandboxCanalSesion.objects.filter(telefono__in=numeros)
            .exclude(plan='')
            .values_list('telefono', 'plan')
        )
    sin_propio = [
        est.pk for est in filas
        if not (sesiones.get(tels.get(est.pk, ''), '') or '').strip()
    ]
    grupos = {}
    if sin_propio:
        vigentes = GrupoEstudiantes.objects.filter(
            activo=True,
            plan_linea_meta__gt='',
            estudiantes__pk__in=sin_propio,
            cliente__activo=True,
        ).filter(
            Q(cliente__fecha_fin_suscripcion__isnull=True)
            | Q(cliente__fecha_fin_suscripcion__gte=date.today())
        ).order_by('fecha_creacion', 'id')
        for pk, plan in vigentes.values_list('estudiantes__pk', 'plan_linea_meta'):
            grupos[pk] = plan
    hoy = date.today()
    salida = {}
    for est in filas:
        propio = (sesiones.get(tels.get(est.pk, ''), '') or '').strip()
        org = ''
        cliente = est.cliente if est.cliente_id else None
        if cliente is not None and cliente.activo:
            fin = cliente.fecha_fin_suscripcion
            if fin is None or fin >= hoy:
                org = (cliente.plan_linea_meta or '').strip()
        clave = propio or grupos.get(est.pk) or org
        salida[est.pk] = cortas.get(clave, 'Sin plan')
    return salida
