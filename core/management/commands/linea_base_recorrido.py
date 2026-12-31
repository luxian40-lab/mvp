"""Línea base del recorrido por línea (paso 0 de docs/PLAN_EKI_UNICO_SIN_MENU.md).

Solo lectura. Imprime conteos, nunca teléfonos, nombres ni mensajes.
La línea de una persona es la del primer mensaje entrante que la trae; en el
histórico se deduce del primer mensaje saliente con línea.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

_ASESORES = ('sandbox_nat', 'sandbox_coach', 'sandbox_ia_campo', 'sandbox_ventas', 'sandbox_finanzas',
             'sandbox_cafe', 'BOT_COMERCIAL', 'nati', 'eki_duda_clase')
_COLUMNAS = ('personas', 'modulo_1', 'volvieron_d1', 'preguntaron', 'cierre_chat', 'cierre_operacion',
             'cierre_presencial', 'cierre_sin_origen')


def _clave(tel) -> str:
    return ''.join(c for c in str(tel or '') if c.isdigit())[-10:]


def _excluidos() -> set[str]:
    numeros = []
    for nombre in ('EKI_CAMPANA_META_PRUEBA_NUMEROS', 'EKI_ANALITICA_EXCLUIR_TELEFONOS'):
        valor = getattr(settings, nombre, None) or []
        numeros += valor.split(',') if isinstance(valor, str) else list(valor)
    return {_clave(n) for n in numeros if _clave(n)}


def _actividad(desde, claves: set[str]):
    """Por persona: días en que escribió, línea y si hizo una pregunta propia."""
    from core.canal.models_meta_webhook import MetaWebhookEvento
    from core.models import WhatsappLog

    dias, linea, deducida, pregunto = defaultdict(set), {}, {}, set()
    entrantes = MetaWebhookEvento.objects.filter(recibido_en__gte=desde).order_by('recibido_en')
    for tel, cuando, crudo in entrantes.values_list('telefono', 'recibido_en', 'payload_raw').iterator():
        k = _clave(tel)
        if k not in claves:
            continue
        dias[k].add(timezone.localtime(cuando).date())
        pid = (crudo or {}).get('phone_id') if isinstance(crudo, dict) else ''
        if pid:
            linea.setdefault(k, pid)
    logs = WhatsappLog.objects.filter(fecha__gte=desde).order_by('fecha')
    for tel, cuando, tipo, pid, agente in logs.values_list(
        'telefono', 'fecha', 'tipo', 'phone_id', 'agente_usado',
    ).iterator():
        k = _clave(tel)
        if k not in claves:
            continue
        if tipo == 'INCOMING':
            dias[k].add(timezone.localtime(cuando).date())
        if pid:
            deducida.setdefault(k, pid)
        if agente in _ASESORES:
            pregunto.add(k)
    return dias, {**deducida, **linea}, pregunto


def _volvio(dias: set) -> bool:
    return bool(dias) and (min(dias) + timedelta(days=1)) in dias


def _primer_modulo(curso_ids) -> dict:
    """Primer módulo con contenido: el módulo 0 y la bienvenida no cuentan."""
    from core.models import Modulo

    primero = {}
    for curso_id, numero, titulo in Modulo.objects.filter(curso_id__in=curso_ids).order_by('numero').values_list(
        'curso_id', 'numero', 'titulo',
    ):
        if numero >= 1 and not (titulo or '').strip().lower().startswith('bienvenid'):
            primero.setdefault(curso_id, numero)
    return primero


def _completados(desde) -> set:
    from core.models import EstudianteEventoAprendizaje as Ev

    return set(Ev.objects.filter(created_at__gte=desde, tipo=Ev.TIPO_MODULO_COMPLETADO)
               .values_list('estudiante_id', 'curso_id', 'modulo__numero'))


def medir(dias: int, inactivo: int, cliente_id=None, excluir_ids=()) -> dict:
    from core.lineas.variante import perfil_de
    from core.models import ProgresoEstudiante

    ahora = timezone.now()
    desde = ahora - timedelta(days=dias)
    corte = ahora - timedelta(days=inactivo)
    qs = ProgresoEstudiante.objects.filter(fecha_inicio__gte=desde).exclude(estudiante_id__in=list(excluir_ids))
    if cliente_id:
        qs = qs.filter(estudiante__cliente_id=cliente_id)
    fuera = _excluidos()
    filas = [f for f in qs.values(
        'estudiante_id', 'estudiante__telefono', 'curso_id', 'modulo_actual__numero', 'paso_actual_modulo',
        'completado', 'origen_cierre', 'fecha_inicio', 'fecha_ultimo_avance',
    ) if _clave(f['estudiante__telefono']) not in fuera]
    actividad, lineas, pregunto = _actividad(desde, {_clave(f['estudiante__telefono']) for f in filas})
    primero = _primer_modulo({f['curso_id'] for f in filas})
    hechos = _completados(desde)

    usos, por_linea, vistos, caida = {}, defaultdict(Counter), set(), Counter()
    for f in sorted(filas, key=lambda x: x['fecha_inicio']):
        k = _clave(f['estudiante__telefono'])
        pid = lineas.get(k, '')
        if pid not in usos:
            usos[pid] = perfil_de(pid).uso if pid else 'sin_linea'
        uso = usos[pid]
        c = por_linea[uso]
        numero = f['modulo_actual__numero']
        if f['completado']:
            c[f"cierre_{f['origen_cierre'] or 'sin_origen'}"] += 1
        if (uso, k) not in vistos:
            vistos.add((uso, k))
            c['personas'] += 1
            c['volvieron_d1'] += _volvio(actividad.get(k, set()))
            c['preguntaron'] += k in pregunto
            m1 = primero.get(f['curso_id'])
            c['modulo_1'] += bool(
                (f['estudiante_id'], f['curso_id'], m1) in hechos
                or (not f['completado'] and m1 is not None and numero is not None and numero > m1)
                or (f['completado'] and f['origen_cierre'] == 'chat')
            )
        if not f['completado'] and (f['fecha_ultimo_avance'] or f['fecha_inicio']) < corte:
            caida[(uso, f['curso_id'], numero or 0, f['paso_actual_modulo'])] += 1
    return {'por_linea': dict(por_linea), 'caida': caida}


class Command(BaseCommand):
    help = 'Línea base del recorrido por línea y punto donde se detiene la gente. Solo lectura.'

    def add_arguments(self, parser):
        parser.add_argument('--dias', type=int, default=90)
        parser.add_argument('--inactivo', type=int, default=14, help='Días sin avanzar para contar abandono.')
        parser.add_argument('--cliente-id', type=int, default=None)
        parser.add_argument('--excluir', default='', help='Ids de fichas de prueba separados por coma.')
        parser.add_argument('--top', type=int, default=20)

    def handle(self, *args, **o):
        from django.db.models import Count

        from core.models import EventOutbox

        dias = max(1, o['dias'])
        excluir = [int(x) for x in o['excluir'].split(',') if x.strip().isdigit()]
        r = medir(dias, max(1, o['inactivo']), o['cliente_id'], excluir)
        self.stdout.write(f'Recorrido de inscripciones de los últimos {dias} días')
        self.stdout.write('linea | ' + ' | '.join(_COLUMNAS))
        for uso, c in sorted(r['por_linea'].items()):
            self.stdout.write(uso + ' | ' + ' | '.join(str(c[col]) for col in _COLUMNAS))
        self.stdout.write(f"Sin avanzar hace {o['inactivo']} días o más")
        self.stdout.write('linea | curso | modulo | paso | personas')
        for (uso, curso, modulo, paso), n in r['caida'].most_common(o['top']):
            self.stdout.write(f'{uso} | {curso} | {modulo} | {paso} | {n}')
        piloto = EventOutbox.objects.filter(
            event_type__startswith='piloto.', occurred_at__gte=timezone.now() - timedelta(days=dias),
        )
        if o['cliente_id']:
            piloto = piloto.filter(org_id=o['cliente_id'])
        self.stdout.write('Piloto: decision | veces | personas')
        for f in piloto.values('event_type').annotate(
            n=Count('id'), p=Count('actor_pseudo', distinct=True),
        ).order_by('event_type'):
            self.stdout.write(f"{f['event_type']} | {f['n']} | {f['p']}")
