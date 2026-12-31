"""Piloto «Seguir» y «Tengo una duda» en lugar del menú.

Corre dentro del despacho, después de las puertas (registro, habeas, cédula)
y de la guarda del reto. Solo atiende a personas del piloto con un curso
abierto. Si el curso espera una respuesta, o algo falla, devuelve None y el
turno sigue como siempre. Ver docs/PLAN_EKI_UNICO_SIN_MENU.md.
"""
from __future__ import annotations

import importlib
import logging
import re
import unicodedata
from dataclasses import dataclass, field

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone
from redis.exceptions import RedisError
from requests import RequestException

logger = logging.getLogger(__name__)

_ERRORES = (DatabaseError, RedisError, RequestException, OSError, ValueError, TypeError, LookupError)

ID_SEGUIR = 'continuemos'
ID_DUDA = 'eki_duda'
BOTONES = [(ID_SEGUIR, 'Seguir'), (ID_DUDA, 'Tengo una duda')]

AGENTE_INICIO = 'eki_inicio'
AGENTE_PIDE_DUDA = 'eki_pide_duda'
AGENTE_DUDA_CLASE = 'eki_duda_clase'
AGENTE_REPREGUNTA = 'eki_repregunta'

_SALUDOS = frozenset({
    'hola', 'holaa', 'hola eki', 'hi', 'hey', 'buenas', 'buen dia', 'buenos dias',
    'buenas tardes', 'buenas noches', 'hola buenos dias', 'hola buenas tardes',
    'hola buenas noches', 'hola buenas', 'hola buen dia',
})
_DUDA = frozenset({ID_DUDA, 'tengo una duda', 'tengo una pregunta', 'una duda', 'una pregunta', 'duda'})
_SEGUIR = frozenset({'seguir', 'seguir_curso'})
_CURSOS = frozenset({'curso', 'cursos', 'ver cursos', 'otro curso'})
_ASESORIA = frozenset({'asesor', 'asesoria'})
_CLASE = re.compile(
    r'\b(leccion|modulo|curso|clase|tema|video|ejemplo|significa|quiere decir|no entendi|no entiendo|'
    r'no comprendo|explique\w*|explica\w*|aclare\w*|aclara\w*|esto|eso|esta parte)\b'
)
_VACIAS = frozenset({'para', 'como', 'sobre', 'desde', 'entre', 'cuando', 'donde', 'tiene', 'hacer', 'puede'})


def _mod(nombre: str):
    return importlib.import_module(nombre)


def _norm(texto: str) -> str:
    t = unicodedata.normalize('NFD', (texto or '').lower())
    t = ''.join(c for c in t if unicodedata.category(c) != 'Mn')
    return ' '.join(re.sub(r'[^\w\s]', ' ', t).split())


def _ids(nombre: str) -> set[int]:
    return {int(x) for x in re.findall(r'\d+', str(getattr(settings, nombre, '') or ''))}


def _entero(nombre: str, defecto: int) -> int:
    try:
        return int(getattr(settings, nombre, defecto))
    except (TypeError, ValueError):
        return defecto


def _cache(accion: str, *args, **kwargs):
    from django.core.cache import cache

    try:
        return getattr(cache, accion)(*args, **kwargs)
    except (RedisError, OSError):
        logger.warning('dos_botones_cache accion=%s', accion, exc_info=True)
        return None


@dataclass
class Turno:
    decision: object
    payload: object
    body: str
    from_n: str
    tel: str
    linea: str
    est: object
    progreso: object
    perfil: object
    asesores: list = field(default_factory=list)

    @property
    def t(self) -> str:
        return _norm(self.body)

    @property
    def tu(self) -> bool:
        return bool(_mod('core.lineas.agricapital_experiencia').estudiante_es_agricapital(self.est))

    def decir(self, usted: str, tu: str) -> str:
        return tu if self.tu else usted

    def clave(self, nombre: str) -> str:
        return f'eki:dos_botones:{nombre}:{self.linea}:{self.tel}'


def en_piloto(est) -> bool:
    if est is None or not getattr(settings, 'EKI_DOS_BOTONES_ENABLED', False):
        return False
    return est.pk in _ids('EKI_DOS_BOTONES_ESTUDIANTES') or (
        est.cliente_id is not None and est.cliente_id in _ids('EKI_DOS_BOTONES_CLIENTES')
    )


def atender(decision, payload, body: str, from_n: str) -> str | None:
    """'handled' si respondió, None si el turno sigue. Puede reescribir `decision`."""
    if not getattr(settings, 'EKI_DOS_BOTONES_ENABLED', False):
        return None
    try:
        turno = _preparar(decision, payload, body, from_n)
        return _atender(turno) if turno is not None else None
    except _ERRORES:
        logger.exception('dos_botones_fail')
        return None


def _preparar(decision, payload, body: str, from_n: str) -> Turno | None:
    perfil = _mod('core.lineas.variante').perfil_de()
    if not (perfil.menu and perfil.asesores):
        return None
    tel = decision.telefono_usuario
    body = (body or '').strip()
    if not tel or not body or body == '[AUDIO_NO_TRANSCRITO]':
        return None
    est = _mod('core.canal.utils_telefono').estudiante_por_telefono(tel)
    if not en_piloto(est) or not est.acepto_terminos or est.estado_chat != 'ACTIVO':
        return None
    linea = _mod('core.lineas.sesion').phone_id_sesion()
    if not linea:
        return None
    turno = Turno(decision, payload, body, from_n, tel, linea, est, None, perfil)
    abiertos = _abiertos(est, linea)
    if _curso_espera(est, abiertos):
        _ceder_al_curso(turno)
        return None
    progreso = _progreso(est, abiertos)
    if progreso is None:
        return None
    plan = _mod('core.sandbox_menu').resolver_plan(tel)
    if not plan.activo:
        return None
    turno.progreso = progreso
    if plan.incluye_asesor:
        turno.asesores = [m for m in _mod('core.lineas.oferta').modos_agente(tel) if m != 'entrevistas']
    return turno


def _curso_espera(est, abiertos) -> bool:
    """Evaluación, selección de curso, corrección de datos o formulario abierto."""
    if (est.estado_onboarding or '').startswith('esperando'):
        return True
    if any(p.esperando_respuesta_evaluacion_paso for p in abiertos):
        return True
    if _mod('core.conversacion.correccion_datos').estudiante_en_flujo_correccion(est):
        return True
    return bool(_mod('core.puentes').debe_usar_agente_formulario(est))


def _ceder_al_curso(turno: Turno) -> None:
    """La respuesta que el curso espera no se pierde en el menú."""
    menu = _mod('core.sandbox_menu')
    _cache('delete', turno.clave('duda'))
    if turno.t in _SALUDOS or turno.decision.action in ('catalogo_general', 'continuar_curso'):
        return
    eleccion = menu._normalizar_eleccion_raiz(turno.body)
    if eleccion and not turno.t.isdigit():
        return
    if turno.t in _DUDA:
        return
    _modo(turno, 'cursos')
    turno.decision.action = 'cursos'


def _abiertos(est, linea):
    from django.db.models import F

    from core.models import ProgresoEstudiante

    return list(
        _mod('core.lineas.cursos_linea').solo_de_la_linea(
            ProgresoEstudiante.objects.filter(estudiante=est, completado=False, curso__activo=True), linea,
        )
        .select_related('curso', 'modulo_actual')
        .order_by(F('fecha_ultimo_avance').desc(nulls_last=True), '-fecha_inicio')[:10]
    )


def _progreso(est, abiertos):
    """Curso abierto de esta línea. Con varios y ninguno en foco, decide el flujo de siempre."""
    if not abiertos:
        return None
    activo = (est.contexto_temporal or {}).get('curso_activo_id')
    foco = next((p for p in abiertos if str(p.curso_id) == str(activo)), None)
    if foco is None and len(abiertos) == 1:
        return abiertos[0]
    return foco


def _atender(turno: Turno) -> str | None:
    menu = _mod('core.sandbox_menu')
    t, accion = turno.t, turno.decision.action
    pendiente = _cache('get', turno.clave('duda')) or ''
    if pendiente:
        _cache('delete', turno.clave('duda'))

    if t in _SALUDOS:
        return _inicio(turno)
    if t in _DUDA:
        return _pedir_duda(turno)
    if t in _SEGUIR or (t in ('continuemos', 'continuar') and accion != 'cursos'):
        return _seguir(turno)
    if t in ('continuemos', 'continuar'):
        _anotar(turno, 'seguir')
        return None
    if t in _CURSOS:
        return _cursos(turno)
    if t in _ASESORIA and turno.asesores:
        return _pedir_duda(turno, 'asesoria')
    if turno.decision.es_toque or accion in ('catalogo_general', 'continuar_curso', 'pedir_habeas', 'pedir_cedula', 'confirmar_datos'):
        return None
    if menu._normalizar_eleccion_raiz(turno.body) or menu.es_comando_reiniciar(turno.body):
        return None
    if _mod('core.conversacion.intent_detector').mensaje_indica_listo(turno.body):
        if t == 'listo' and accion == 'show_menu':
            _a_curso(turno)
        return None
    if _es_del_curso(turno):
        if accion != 'cursos':
            _a_curso(turno)
        return None
    if pendiente:
        return _resolver_duda(turno, pendiente)
    if accion == 'show_menu':
        if _mod('core.lineas.principal.confirmar_curso').leer(turno.tel, turno.linea):
            return None
        if len(t.split()) < 3:
            return _inicio(turno)
        return _resolver_duda(turno, 'libre')
    if accion == 'cursos' and _parece_duda(turno.body):
        if _mod('core.conversacion.avance_whatsapp').espera_continuar_post_reto(turno.est):
            return None
        return _resolver_duda(turno, 'clase')
    return None


def _parece_duda(texto: str) -> bool:
    return bool(_mod('core.conversacion.intent_detector').mensaje_parece_pregunta_companero(texto))


def _es_del_curso(turno: Turno) -> bool:
    """Soporte, material y corrección de datos los atiende el curso."""
    pqrs = _mod('core.pqrs_agent')
    if pqrs.mensaje_activa_soporte(turno.body) or pqrs.obtener_ticket_pqrs_abierto(turno.est):
        return True
    if turno.body.lower() in _mod('core.lineas.pqrs_linea')._CLAVES_CORREGIR:
        return True
    corr = _mod('core.conversacion.correccion_datos')
    if corr.es_comando_correccion(corr.normalizar_texto(turno.body)):
        return True
    camp = _mod('core.campanas.campana_respuestas')
    if camp.clasificar_respuesta_campana(turno.body) and camp.campana_unica_pendiente_respuesta(turno.tel, turno.est):
        return True
    if _mod('core.curso.media_recuperacion').es_pedido_reenvio_media(turno.body):
        return True
    return _mod('core.conversacion.turno_leccion').clasificar_mensaje_leccion(turno.body) == 'media'


def _modo(turno: Turno, modo: str) -> None:
    menu = _mod('core.sandbox_menu')
    menu._set_modo(menu._get_or_create_sesion(turno.tel), modo)


def _fijar_curso(turno: Turno) -> None:
    ctx = dict(turno.est.contexto_temporal or {})
    campos = []
    if ctx.get('curso_activo_id') != turno.progreso.curso_id:
        ctx['curso_activo_id'] = turno.progreso.curso_id
        turno.est.contexto_temporal = ctx
        campos.append('contexto_temporal')
    if turno.est.estado_onboarding == 'curso_finalizado':
        # La línea cerró otro curso. Igual que al inscribir: sin esto Seguir pide un segundo toque.
        turno.est.estado_onboarding = 'completado'
        campos.append('estado_onboarding')
    if campos:
        turno.est.save(update_fields=campos)


def _a_curso(turno: Turno) -> None:
    _fijar_curso(turno)
    _modo(turno, 'cursos')
    turno.decision.action = 'cursos'


def _anotar(turno: Turno, que: str) -> None:
    """Rastro sin texto ni municipio para medir el piloto."""
    from core.analitica.hecho_outbox import emitir_hecho_outbox

    logger.info('dos_botones decision=%s linea=%s', que, turno.perfil.uso)
    try:
        emitir_hecho_outbox(
            event_type=f'piloto.{que}',
            payload={'linea': turno.perfil.uso, 'curso_id': turno.progreso.curso_id},
            org_id=turno.est.cliente_id,
            actor_tipo='estudiante',
            actor_id=turno.est.pk,
        )
    except (DatabaseError, OSError, ValueError):
        logger.exception('dos_botones_anotar')


def _enviar(turno: Turno, texto: str, agente: str, *, botones: bool = False) -> str | None:
    sender = _mod('core.lineas.sender').sender_de_linea(turno.linea)
    if botones:
        res = sender.botones(turno.tel, texto, BOTONES, agente=agente)
    else:
        res = sender.texto(turno.tel, texto, agente=agente)
    return 'handled' if (res or {}).get('success') else None


def _avance(turno: Turno) -> str:
    progreso = turno.progreso
    # Por posición: varios cursos empiezan en el módulo 0.
    ids = list(_mod('core.curso.modulo_publicacion').modulos_publicados_wa_qs(progreso.curso)
               .order_by('numero', 'id').values_list('id', flat=True))
    total = len(ids)
    parte = ids.index(progreso.modulo_actual_id) + 1 if progreso.modulo_actual_id in ids else 0
    if parte:
        return turno.decir('Va', 'Vas') + f' en la parte {parte} de {total} de *{progreso.curso.nombre}*.'
    return turno.decir('Tiene', 'Tienes') + f' abierto el curso *{progreso.curso.nombre}*.'


def _inicio(turno: Turno) -> str | None:
    _mod('core.lineas.principal.confirmar_curso').olvidar(turno.tel, turno.linea)
    texto = f"Hola. {_avance(turno)}\n\n" + turno.decir(
        '¿Seguimos? También puede escribirme o mandarme un audio con su duda.',
        '¿Seguimos? También puedes escribirme o mandarme un audio con tu duda.',
    )
    salida = _enviar(turno, texto, AGENTE_INICIO, botones=True)
    if salida:
        _fijar_curso(turno)
        _modo(turno, 'cursos')
        _anotar(turno, 'inicio')
    return salida


def _pedir_duda(turno: Turno, tipo: str = 'libre') -> str | None:
    _cache('set', turno.clave('duda'), tipo, timeout=_entero('EKI_DOS_BOTONES_ESPERA_SEG', 1800))
    texto = turno.decir(
        'Claro. Cuénteme su duda, escrita o en un audio.',
        'Claro. Cuéntame tu duda, escrita o en un audio.',
    )
    salida = _enviar(turno, texto, AGENTE_PIDE_DUDA)
    if salida:
        _modo(turno, 'cursos')
        _anotar(turno, 'pide_duda')
    return salida


def _seguir(turno: Turno) -> str | None:
    _a_curso(turno)
    _anotar(turno, 'seguir')
    if not turno.perfil.carrusel:
        rc = _mod('core.lineas.registro_cursos')
        if rc._solo_agricapital(turno.est.cliente_id) and rc._avanzar(turno.tel, ID_SEGUIR):
            return 'handled'
    if isinstance(turno.payload, dict) and getattr(turno.payload, '_mutable', True):
        turno.payload['Body'] = ID_SEGUIR
        return None
    turno.decision.action = 'seguir_curso'
    return None


def _cursos(turno: Turno) -> str | None:
    if not turno.perfil.carrusel:
        rc = _mod('core.lineas.registro_cursos')
        if rc._solo_agricapital(turno.est.cliente_id):
            _anotar(turno, 'cursos')
            rc.atender_cursos(turno.tel, '', turno.est.cliente_id)
            return 'handled'
    _modo(turno, 'formacion')
    turno.decision.action = 'show_formacion'
    _anotar(turno, 'cursos')
    return None


def _resolver_duda(turno: Turno, tipo: str) -> str | None:
    if tipo == 'asesoria' and turno.asesores:
        destino, fuente = _solo_asesor(turno)
    elif not turno.asesores:
        destino, fuente = 'clase', 'sin_llm'
    else:
        destino, fuente = elegir_destino(turno)
    if destino == 'clase':
        return _responder_clase(turno)
    if destino:
        return _a_asesor(turno, destino, fuente)
    if tipo == 'clase':
        return None
    if tipo == 'repregunta':
        return _responder_clase(turno)
    _cache('set', turno.clave('duda'), 'repregunta', timeout=_entero('EKI_DOS_BOTONES_ESPERA_SEG', 1800))
    _anotar(turno, 'repregunta')
    return _enviar(turno, turno.decir(
        '¿Me cuenta un poco más? ¿Qué está pasando o qué quiere resolver?',
        '¿Me cuentas un poco más? ¿Qué está pasando o qué quieres resolver?',
    ), AGENTE_REPREGUNTA)


def _solo_asesor(turno: Turno) -> tuple[str, str]:
    menu = _mod('core.sandbox_menu')
    if _mod('core.agentes.sandbox_agentes').excedio_cupo_ia_linea(turno.tel):
        agente, fuente = menu.clasificar_asesoria(turno.body) or turno.asesores[0], 'sin_llm'
    else:
        agente, fuente, _, _ = menu._derivar_con_contexto(turno.body, turno.tel, turno.asesores)
        if fuente == 'sin_llm':
            agente = menu.clasificar_asesoria(turno.body)
    return (agente if agente in turno.asesores else ''), fuente or 'sin_llm'


def _a_asesor(turno: Turno, agente: str, fuente: str) -> None:
    _modo(turno, agente)
    turno.decision.action = agente
    turno.decision.saludo_entrada = False
    turno.decision.derivado = True
    turno.decision.es_toque = False
    _mod('core.lineas.principal.derivaciones').registrar(turno.tel, turno.body, agente, fuente=fuente)
    _anotar(turno, f'asesor.{agente}')
    return None


def _responder_clase(turno: Turno) -> str | None:
    """Duda de la lección: no gasta cupo de asesoría ni avanza el curso."""
    clave = turno.clave(f'clase:{timezone.localdate().isoformat()}')
    usadas = int(_cache('get', clave) or 0)
    if usadas >= _entero('EKI_DOS_BOTONES_DUDAS_DIA', 10):
        _anotar(turno, 'tope_clase')
        return _enviar(turno, 'Por hoy ya resolvimos varias dudas de la lección. Mañana seguimos con más.',
                       AGENTE_INICIO, botones=True)
    modulo = turno.progreso.modulo_actual
    tutor = _mod('core.agentes.tutor_ia_modulo')
    cuerpo = '' if _mod('core.agentes.presupuesto_llm').debe_degradar() else (tutor.generar_respuesta_asistente(
        [modulo] if modulo is not None else [],
        turno.body,
        estudiante_nombre=turno.est.nombre or 'Estudiante',
        nombre_asistente='Compañero',
    ) or '').strip()
    if not cuerpo or cuerpo == tutor._fallback_respuesta_asistente():
        _anotar(turno, 'clase_sin_respuesta')
        return _enviar(turno, turno.decir(
            'Ahora no pude responder esa duda. Inténtelo de nuevo en un rato.',
            'Ahora no pude responder esa duda. Inténtalo de nuevo en un rato.',
        ), AGENTE_INICIO, botones=True)
    salida = _enviar(turno, cuerpo, AGENTE_DUDA_CLASE, botones=True)
    if salida:
        _cache('set', clave, usadas + 1, timeout=26 * 3600)
        _modo(turno, 'cursos')
        _anotar(turno, 'clase')
    return salida


def _texto_leccion(progreso) -> str:
    m = progreso.modulo_actual
    partes = [progreso.curso.nombre or '', getattr(progreso.curso, 'descripcion', '') or '']
    if m is not None:
        partes += [m.titulo or '', m.descripcion or '', (m.contenido or '')[:600]]
    return '\n'.join(p for p in partes if p)[:1200]


def destino_por_reglas(texto: str, leccion: str, asesores: list) -> str:
    """Sin modelo: ante la duda gana la clase, que no gasta cupo."""
    t = _norm(texto)
    if _CLASE.search(t):
        return 'clase'
    propias = {w for w in _norm(leccion).split() if len(w) > 4 and w not in _VACIAS}
    if propias & set(t.split()):
        return 'clase'
    agente = _mod('core.sandbox_menu').clasificar_asesoria(texto)
    return agente if agente in asesores else ''


def elegir_destino(turno: Turno) -> tuple[str, str]:
    """('clase' | asesor | '', 'llm' | 'sin_llm'). Una sola llamada al modelo."""
    leccion = _texto_leccion(turno.progreso)
    api_key = (getattr(settings, 'OPENAI_API_KEY', None) or '').strip()
    perfiles = _mod('core.lineas.principal.derivar_asesoria')._PERFILES
    opciones = [a for a in turno.asesores if a in perfiles]
    if not api_key or _mod('core.agentes.presupuesto_llm').debe_degradar():
        return destino_por_reglas(turno.body, leccion, opciones), 'sin_llm'
    lista = '\n'.join(f'- {a}: {perfiles[a]}' for a in opciones)
    sistema = (
        'Una persona del campo en Colombia estudia un curso por WhatsApp y escribe un mensaje. '
        'Elija quién debe responder.\n\n'
        f'- clase: pregunta sobre lo que enseña la lección, pide que le expliquen algo o se refiere a ella.\n{lista}\n\n'
        f'Lección actual:\n{leccion}\n\n'
        f"Responda una sola palabra: clase, {', '.join(opciones)} o ninguno. "
        'Si sirve para la clase y para otro, responda clase. '
        'ninguno si el mensaje no dice qué necesita.'
    )
    llm = _mod('core.agentes.openai_compat')
    token = llm.contexto_uso_llm(telefono=turno.tel, agente='derivar_asesoria')
    try:
        resp = llm.completar_chat(
            llm.cliente_openai(api_key),
            getattr(settings, 'EKI_ASESORIA_MODELO', 'gpt-6.1-terra'),
            [{'role': 'system', 'content': sistema}, {'role': 'user', 'content': turno.body[:600]}],
            20,
        )
    finally:
        token.var.reset(token)
    if not resp:
        return destino_por_reglas(turno.body, leccion, opciones), 'sin_llm'
    validas = {'clase', *opciones}
    palabras = re.findall(r'[a-z_]+', resp.lower())
    elegido = next((p for p in palabras if p in validas), '')
    if not elegido and 'ninguno' not in palabras:
        return destino_por_reglas(turno.body, leccion, opciones), 'sin_llm'
    return elegido, 'llm'
