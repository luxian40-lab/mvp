"""Menú sandbox: Agentes (submenú) | Cursos — línea Meta Cloud API.

No afecta WABA de cursos en Twilio ni `numero_whatsapp_nat` de orgs.
Activar/desactivar: SANDBOX_MENU_ENABLED (default True).
Transporte: SANDBOX_PROVEEDOR=meta (default).
"""
from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone

# Reexports puertas / menú / línea principal: __getattr__ al final (patch en tests).
_pl = importlib.import_module('core.canal.planes_linea')
PLAN_CURSO_ASESOR = _pl.PLAN_CURSO_ASESOR
TEXTO_PLAN_SIN_ASESOR = _pl.TEXTO_PLAN_SIN_ASESOR
TEXTO_MENU = _pl.texto_menu_plan(_pl.plan_por_clave(_pl.PLAN_CURSO_ASESOR))

logger = logging.getLogger(__name__)

MODO_MENU = 'menu'
MODO_AGENTES = 'agentes'
MODO_NAT = 'nat'
MODO_COACH = 'coach'
MODO_IA_CAMPO = 'ia_campo'
MODO_VENTAS = 'ventas'
MODO_FINANZAS = 'finanzas'
MODO_ENTREVISTAS = 'entrevistas'
MODO_CAFE = 'cafe'
MODO_CURSOS = 'cursos'
MODO_FORMACION = 'formacion'
MODO_ASESORIA = 'asesoria'

MODOS_AGENTE = (
    MODO_NAT, MODO_COACH, MODO_IA_CAMPO, MODO_VENTAS, MODO_FINANZAS, MODO_CAFE, MODO_ENTREVISTAS,
)
_ACCIONES_ASESOR = frozenset({
    'show_agentes', 'show_asesoria', 'repreguntar_asesoria',
    'nat', 'coach', 'ia_campo', 'ventas', 'finanzas', 'cafe', 'entrevistas',
})

TEXTO_FORMACION = (
    "¿Qué le gustaría aprender para tomar mejores decisiones?\n\n"
    "Escríbalo en un mensaje. Si ya está inscrito en un curso eki, "
    "seguimos ese curso en esta misma línea, sin reiniciar el avance.\n\n"
    "_*menu* para volver._"
)

def texto_asesoria(tope: int) -> str:
    return (
        "Si usted tuviera la oportunidad de preguntarle a un experto sobre cómo "
        "mejorar su productividad, la de su negocio, o quiere tomar mejores "
        "decisiones, ¿qué preguntaría?\n\n"
        "Escríbala y lo llevamos al agente que corresponde. "
        f"Tiene hasta {tope} preguntas este mes.\n\n"
        "_*menu* para volver._"
    )


TEXTO_ASESORIA = texto_asesoria(60)

TEXTO_CURSO_NO_INSCRITO = (
    "Esta línea no abre cursos nuevos.\n\n"
    "Si su organización ya lo inscribió en eki, escriba *2* desde el WhatsApp "
    "registrado. Si aún no está en un curso, pida a su coordinador que lo inscriba "
    "en el admin.\n\n"
    "_*menu* para volver._"
)

def texto_cupo_ia(tope: int) -> str:
    if tope <= 0:
        return TEXTO_PLAN_SIN_ASESOR
    return (
        f"Este mes ya usó las {tope} preguntas del asesor.\n\n"
        "Puede seguir su curso de formación, o escribir *menu*. "
        "El cupo se reinicia el próximo mes."
    )


TEXTO_CUPO_IA = texto_cupo_ia(60)

TEXTO_TOQUE_NO_PREGUNTA = (
    "Escriba su pregunta con sus palabras. "
    "Un botón no cuenta como pregunta.\n\n"
    "_*menu* para volver._"
)


def _es_toque(payload: Any) -> bool:
    """True si el mensaje es un botón o una lista, no un texto escrito."""
    if not isinstance(payload, dict):
        return False
    tipo = str(payload.get('_eki_tipo') or '').strip().lower()
    if tipo in ('interactive', 'button'):
        return True
    for clave in ('ButtonPayload', 'ButtonText', 'ListId', 'ListTitle'):
        if str(payload.get(clave) or '').strip():
            return True
    return False

TEXTO_AGENTES = (
    "🤖 *Asesoría*\n\n"
    "1️⃣ *Agrónomo* — Experto agrónomo\n"
    "2️⃣ *Coach* — Motivación y metas diarias\n"
    "3️⃣ *Innovación e IA* — Mejor apropiación tecnológica\n"
    "4️⃣ *Ventas* — Aumenta tus ingresos\n"
    "5️⃣ *Finanzas* — Educación financiera a tu alcance\n\n"
    "Escribe *1*, *2*, *3*, *4* o *5*.\n"
    "*reiniciar* = memoria nueva · *menu* = menú principal."
)

# Quick reply de la campaña o de las plantillas de bienvenida.
_BOTONES_INICIO_PLANTILLA = frozenset({'iniciar', 'empezar', 'listo'})

# Comandos para cortar memoria (todos los agentes sandbox).
_COMANDOS_REINICIAR = frozenset({
    'reiniciar',
    'reset',
    'nueva',
    'nuevo',
    'limpiar',
    'limpiar memoria',
    'empezar de nuevo',
    'empezar nuevamente',
    'borra memoria',
    'borrar memoria',
})


@dataclass
class SandboxRouteDecision:
    action: str
    # show_menu | show_agentes | nat | coach | ia_campo | ventas | cursos | cursos_bootstrap
    from_number: str = ''
    telefono_usuario: str = ''
    texto_menu: str = TEXTO_MENU
    reset_nat: bool = False  # True = comando *reiniciar* (corte de memoria)
    saludo_entrada: bool = False  # Entró por menú; no pasar "1"/"2" al LLM
    es_toque: bool = False  # Botón o lista: no es una pregunta escrita
    derivado: bool = False  # El agente lo eligió la derivación, no la persona
    agente_secundario: str = ''  # Otro asesor que también sirve para lo que pidió


def sandbox_menu_enabled() -> bool:
    return bool(getattr(settings, 'SANDBOX_MENU_ENABLED', True))


def sandbox_number() -> str:
    return importlib.import_module('core.agentes.nati').normalizar_telefono_whatsapp(
        getattr(settings, 'BOT_COMERCIAL_SANDBOX_NUMBER', '14155238886') or '14155238886'
    )


def es_destino_sandbox(to_or_payload: Any) -> bool:
    from core.canal.sandbox_canal import (
        es_inbound_twilio_http,
        inbound_es_meta,
        phone_id_es_sandbox,
        sandbox_via_meta,
        to_es_sandbox,
    )

    if not sandbox_menu_enabled():
        return False
    if sandbox_via_meta() and inbound_es_meta(to_or_payload):
        return True
    if phone_id_es_sandbox(to_or_payload):
        return True
    if not to_es_sandbox(to_or_payload):
        return False
    if sandbox_via_meta() and es_inbound_twilio_http(to_or_payload):
        return False
    return True


def _extract_from_body(payload: Any) -> tuple[str, str, str]:
    if isinstance(payload, str) or payload is None:
        return '', '', ''
    try:
        from_raw = payload.get('From', '')  # type: ignore[union-attr]
        to_raw = payload.get('To', '')  # type: ignore[union-attr]
        body = (payload.get('Body', '') or '').strip()  # type: ignore[union-attr]
    except Exception:
        return '', '', ''
    if not body:
        try:
            from core.conversacion.habeas_respuestas import texto_desde_webhook_twilio

            body = (texto_desde_webhook_twilio(payload, '') or '').strip()
        except Exception:
            body = ''
    return (
        importlib.import_module('core.agentes.nati').normalizar_telefono_whatsapp(from_raw),
        importlib.import_module('core.agentes.nati').normalizar_telefono_whatsapp(to_raw),
        body,
    )


def _es_boton_inicio_flujo(body: str) -> bool:
    """Listo / Iniciar / Empezar, o el mismo botón citado debajo del texto de la plantilla."""
    t = (body or '').strip().lower()
    if not t:
        return False
    if t in _BOTONES_INICIO_PLANTILLA:
        return True
    return t.splitlines()[-1].strip() in _BOTONES_INICIO_PLANTILLA


def _body_o_audio_transcrito(payload: Any, body: str) -> str:
    """Si Body vacío y hay audio, transcribe (Coach/Profe/comandos)."""
    if (body or '').strip():
        return body
    if payload is None or isinstance(payload, str):
        return body
    try:
        num_media = int(payload.get('NumMedia', 0) or 0)  # type: ignore[union-attr]
    except (TypeError, ValueError):
        num_media = 0
    if num_media < 1:
        return body
    try:
        media_url = (payload.get('MediaUrl0') or '').strip()  # type: ignore[union-attr]
        media_type = (payload.get('MediaContentType0') or '').strip()  # type: ignore[union-attr]
    except Exception:
        return body
    if not media_url:
        return body
    mt = media_type.lower()
    if mt and not any(x in mt for x in ('audio', 'ogg', 'opus', 'mpeg', 'mp4', 'amr', 'wav')):
        return body
    try:
        from core.conversacion.transcripcion_turno import del_turno
        from core.canal.sandbox_canal import inbound_es_meta, transcribir_audio_meta

        if inbound_es_meta(payload) or not media_url.startswith(('http://', 'https://')):
            texto = (del_turno(
                media_url, lambda: transcribir_audio_meta(media_url, media_type or 'audio/ogg'),
            ) or '').strip()
        else:
            from core.views import _transcribir_audio_twilio

            texto = (_transcribir_audio_twilio(media_url, media_type=media_type or 'audio/ogg') or '').strip()
        if texto:
            logger.info('sandbox_audio_transcrito chars=%s', len(texto))
            return texto
    except Exception:
        logger.exception('sandbox_audio_transcribe_fail')
    return body


def _get_or_create_sesion(telefono: str):
    from core.lineas.sesion import sesion_de

    return sesion_de(telefono)


def _set_modo(sesion, modo: str, *, reset_nat: bool = False) -> None:
    anterior = sesion.modo
    sesion.modo = modo
    fields = ['modo', 'actualizado_en']
    if reset_nat:
        sesion.memoria_corte_en = timezone.now()
        fields.append('memoria_corte_en')
    sesion.save(update_fields=fields)
    if anterior != modo and getattr(settings, 'EKI_ASESORIA_CONTEXTO', False):
        _marcar_correccion(sesion.telefono, anterior, modo)


def _marcar_correccion(telefono: str, anterior: str, nuevo: str) -> None:
    from core.lineas.principal.derivaciones import marcar_si_corrige

    try:
        marcar_si_corrige(telefono, anterior, nuevo)
    except DatabaseError:
        logger.exception('derivacion_correccion_fail')


def clasificar_asesoria(texto: str) -> str | None:
    """Lleva la pregunta libre al agente. None si no alcanza para decidir."""
    t = (texto or '').strip().lower()
    if not t or t in ('1', '2', '3', '4', '5', '6'):
        return None
    if any(w in t for w in (
        'finanza', 'gasto', 'deuda', 'préstamo', 'prestamo', 'crédito', 'credito',
        'ahorro', 'presupuesto', 'utilidad',
    )):
        return MODO_FINANZAS
    if any(w in t for w in ('venta', 'precio', 'cliente', 'cerrar', 'comercial', 'negocio')):
        return MODO_VENTAS
    if any(w in t for w in ('café', 'cafe', 'cafetal', 'cafeto', 'caficult', 'broca', 'cenicaf')):
        return MODO_NAT
    if any(w in t for w in (
        'plaga', 'cultivo', 'suelo', 'cosecha', 'fertil', 'finca', 'agron',
    )):
        return MODO_NAT
    if any(w in t for w in ('hábit', 'habit', 'motiv', 'constancia', 'ánimo', 'animo')):
        return MODO_COACH
    if any(w in t for w in (
        'inteligencia artificial', 'chatgpt', 'tecnolog', 'whatsapp', 'profe',
    )):
        return MODO_IA_CAMPO
    if any(w in t for w in ('entrevista', 'entrevistas')):
        return MODO_ENTREVISTAS
    return None


PALABRAS_LISTA_AGENTES = frozenset({
    'agentes', 'agente', 'agente ia', 'agentes ia', 'ver agentes', 'lista', 'asesores', 'expertos',
})
_PALABRAS_PREGUNTA_ASESORIA = frozenset({'asesor', 'asesoria', 'asesoría'})


def _normalizar_eleccion_raiz(body: str) -> str | None:
    t = (body or '').strip().lower()
    if t in ('menu', 'menú', 'inicio', 'start'):
        return 'menu'
    if t in ('hola', 'hi', 'hey', 'buenas', 'buen día', 'buenos días'):
        return 'saludo'
    if t in ('1', '1️⃣', 'uno', 'formacion', 'formación', 'aprender'):
        return MODO_FORMACION
    if t in ('2', '2️⃣', 'dos', 'asesoria', 'asesoría', 'asesor'):
        return MODO_ASESORIA
    if t in PALABRAS_LISTA_AGENTES:
        return MODO_AGENTES
    if t in ('seguir', 'seguir_curso'):
        return 'seguir'
    if t in ('curso', 'cursos', 'edu', 'riendas'):
        return MODO_CURSOS
    # Compat: atajos directos
    if t in ('nat', 'nati', 'agronomo', 'agrónomo'):
        return MODO_NAT
    if t in ('coach', 'entrenador'):
        return MODO_COACH
    if t in ('profe', 'profe ia', 'ia campo', 'ia_campo', 'innovacion', 'innovación', 'innovacion e ia', 'innovación e ia'):
        return MODO_IA_CAMPO
    if t in ('ventas', 'venta', 'comercial', 'comercializacion', 'comercialización'):
        return MODO_VENTAS
    if t in ('finanzas', 'finanza', 'experto en finanzas'):
        return MODO_FINANZAS
    if t in ('entrevistas', 'entrevista', 'practicar entrevista'):
        return MODO_ENTREVISTAS
    if t in ('cafe', 'café', 'experto en cafe', 'experto en café'):
        return MODO_NAT
    return None


def _normalizar_eleccion_agentes(body: str) -> str | None:
    t = (body or '').strip().lower()
    if t in ('menu', 'menú', 'inicio', 'atras', 'atrás', 'volver'):
        return 'menu'
    if t in ('1', '1️⃣', 'uno', 'nat', 'nati', 'agronomo', 'agrónomo'):
        return MODO_NAT
    if t in ('2', '2️⃣', 'dos', 'coach', 'entrenador'):
        return MODO_COACH
    if t in ('3', '3️⃣', 'tres', 'profe', 'profe ia', 'ia', 'ia campo', 'innovacion', 'innovación', 'innovacion e ia', 'innovación e ia'):
        return MODO_IA_CAMPO
    if t in ('4', '4️⃣', 'cuatro', 'ventas', 'venta', 'comercial', 'comercializacion', 'comercialización'):
        return MODO_VENTAS
    if t in ('5', '5️⃣', 'cinco', 'finanzas', 'finanza', 'experto en finanzas'):
        return MODO_FINANZAS
    if t in ('entrevistas', 'entrevista', 'practicar entrevista'):
        return MODO_ENTREVISTAS
    if t in ('6', '6️⃣', 'seis', 'cafe', 'café', 'experto en cafe', 'experto en café'):
        return MODO_NAT
    return None


def es_comando_reiniciar(body: str) -> bool:
    t = (body or '').strip().lower()
    if not t:
        return False
    if t in _COMANDOS_REINICIAR:
        return True
    # Variantes cortas / con signos
    t2 = t.replace('!', '').replace('.', '').strip()
    return t2 in _COMANDOS_REINICIAR


def marcar_corte_memoria_nat(telefono: str) -> None:
    """Reinicia memoria conversacional de agentes sandbox para este teléfono."""
    if not telefono:
        return
    sesion = _get_or_create_sesion(telefono)
    sesion.memoria_corte_en = timezone.now()
    sesion.save(update_fields=['memoria_corte_en', 'actualizado_en'])


def memoria_corte_nat(telefono: str):
    """Timestamp de corte: logs anteriores no entran al historial LLM."""
    if not telefono:
        return None
    from core.lineas.sesion import sesion_de

    try:
        return sesion_de(telefono).memoria_corte_en
    except ValueError:
        return None


def _derivar_con_contexto(texto: str, tel: str, permitidos) -> tuple[str | None, str, str, bool]:
    """(agente, fuente, segundo, usó contexto). Sin el flag, la derivación de siempre y sin segundo."""
    from core.lineas.principal.derivar_asesoria import derivar, derivar_detalle

    if not getattr(settings, 'EKI_ASESORIA_CONTEXTO', False):
        agente, fuente = derivar(texto, telefono=tel, permitidos=permitidos)
        return agente, fuente, '', False
    from core.lineas.principal.contexto_asesoria import contexto_persona

    contexto = contexto_persona(tel)
    agente, fuente, segundo = derivar_detalle(
        texto, telefono=tel, permitidos=permitidos, contexto=contexto, con_segundo=True,
    )
    return agente, fuente, segundo, bool(contexto)


def _derivar_pregunta_asesoria(decision: SandboxRouteDecision, sesion, body: str) -> SandboxRouteDecision:
    """La respuesta a «¿Qué quiere mejorar hoy?» va directo al agente que la atiende.

    Sin claridad: una repregunta con los temas; a la segunda, la lista de agentes.
    Sin cupo no se gasta modelo: el agente elegido solo avisa que se acabó.
    """
    from core.lineas.oferta import modos_agente
    from core.lineas.principal.derivar_asesoria import (
        marcar_repregunta,
        olvidar_repregunta,
    )
    from core.agentes.sandbox_agentes import excedio_cupo_ia_linea

    tel = decision.telefono_usuario
    texto = (body or '').strip()
    permitidos = modos_agente(tel)
    agente = None
    segundo = ''
    fuente = ''
    con_contexto = False
    por_nombre = False
    if permitidos and texto and not texto.isdigit():
        agente = _normalizar_eleccion_agentes(texto)
        por_nombre = agente is not None
        if agente is None and excedio_cupo_ia_linea(tel):
            agente = clasificar_asesoria(texto) or permitidos[0]
        elif agente is None:
            agente, fuente, segundo, con_contexto = _derivar_con_contexto(texto, tel, permitidos)
            if fuente == 'sin_llm':
                agente = clasificar_asesoria(texto)
        if agente not in permitidos:
            agente = None
    if permitidos and agente is None and marcar_repregunta(tel):
        decision.action = 'repreguntar_asesoria'
        return decision
    olvidar_repregunta(tel)
    if agente is None:
        _set_modo(sesion, MODO_AGENTES)
        decision.action = 'show_agentes'
        return decision
    _set_modo(sesion, agente)
    decision.action = agente
    decision.saludo_entrada = por_nombre
    decision.derivado = not por_nombre
    if segundo in permitidos and segundo != agente:
        decision.agente_secundario = segundo
    if fuente and getattr(settings, 'EKI_ASESORIA_CONTEXTO', False):
        from core.lineas.principal.derivaciones import registrar

        registrar(
            tel, texto, agente, secundario=decision.agente_secundario, fuente=fuente, con_contexto=con_contexto,
        )
    return decision


def _ruta_asesoria(decision: SandboxRouteDecision, sesion, body: str) -> SandboxRouteDecision:
    # Continuemos/continuar con curso abierto vuelve a la clase (T4).
    # Sin esto, el texto caía a derivar/lista y el alumno no salía de asesoría.
    t = (body or '').strip().lower()
    if t in ('continuemos', 'continuar'):
        abiertos = importlib.import_module(
            'core.lineas.principal.cursos',
        )._abiertos_del_mes
        if abiertos(decision.telefono_usuario):
            _set_modo(sesion, MODO_CURSOS)
            decision.action = 'cursos'
            return decision
    eleccion_ag = _normalizar_eleccion_agentes(body)
    if eleccion_ag == 'menu':
        _set_modo(sesion, MODO_MENU)
        decision.action = 'show_menu'
        return decision
    if t in PALABRAS_LISTA_AGENTES:
        _set_modo(sesion, MODO_AGENTES)
        decision.action = 'show_agentes'
        return decision
    if t in _PALABRAS_PREGUNTA_ASESORIA:
        decision.action = 'show_asesoria'
        return decision
    from core.lineas.variante import perfil_de

    if getattr(settings, 'EKI_ASESORIA_PREGUNTA', False) and not perfil_de().curso_directo:
        return _derivar_pregunta_asesoria(decision, sesion, body)
    agente = eleccion_ag or clasificar_asesoria(body)
    if agente:
        _set_modo(sesion, agente)
        decision.action = agente
        decision.saludo_entrada = True
        return decision
    _set_modo(sesion, MODO_AGENTES)
    decision.action = 'show_agentes'
    return decision


_MODOS_AGENTE_ACCION = (
    (MODO_NAT, 'nat'),
    (MODO_COACH, 'coach'),
    (MODO_IA_CAMPO, 'ia_campo'),
    (MODO_VENTAS, 'ventas'),
    (MODO_FINANZAS, 'finanzas'),
    (MODO_CAFE, 'cafe'),
    (MODO_ENTREVISTAS, 'entrevistas'),
)
_MAPA_MODO_ACCION = dict(_MODOS_AGENTE_ACCION)


def _resolver_boton_inicio_flujo(
    decision: SandboxRouteDecision, sesion, from_tel: str, body: str,
) -> SandboxRouteDecision | None:
    from core.canal.utils_telefono import estudiante_por_telefono

    persona = estudiante_por_telefono(from_tel)
    estado = getattr(persona, 'estado_chat', '') if persona is not None else ''
    if estado == 'ESPERANDO_CEDULA':
        _set_modo(sesion, MODO_CURSOS)
        decision.action = 'pedir_cedula'
        return decision
    if estado == 'CONFIRMANDO_DATOS':
        _set_modo(sesion, MODO_CURSOS)
        decision.action = 'confirmar_datos'
        return decision
    if estado == 'ESPERANDO_HABEAS_DATA' or (
        persona is not None and not persona.acepto_terminos
    ):
        decision.action = 'pedir_habeas'
        return decision
    t_btn = (body or '').strip().lower().splitlines()[-1].strip()
    if t_btn == 'listo' and sesion.modo == MODO_CURSOS:
        return None
    _set_modo(sesion, MODO_MENU)
    decision.action = 'show_menu'
    return decision


def _resolver_modo_agentes(decision: SandboxRouteDecision, sesion, body: str) -> SandboxRouteDecision:
    # Dentro del submenú agentes: priorizar 1/2/3 de agentes
    eleccion_ag = _normalizar_eleccion_agentes(body)
    if eleccion_ag == 'menu':
        _set_modo(sesion, MODO_MENU)
        decision.action = 'show_menu'
        return decision
    accion = _MAPA_MODO_ACCION.get(eleccion_ag)
    if accion:
        _set_modo(sesion, eleccion_ag)
        decision.action = accion
        decision.saludo_entrada = True
        return decision
    # Texto libre con curso abierto vuelve a la clase. Sin curso, la lista.
    abiertos = importlib.import_module(
        'core.lineas.principal.cursos',
    )._abiertos_del_mes
    if abiertos(decision.telefono_usuario):
        _set_modo(sesion, MODO_CURSOS)
        decision.action = 'cursos'
        return decision
    decision.action = 'show_agentes'
    return decision


def _resolver_continuar_leccion(
    decision: SandboxRouteDecision, sesion, from_tel: str, body: str, abiertos_fn,
) -> SandboxRouteDecision | None:
    # Mismo orden que antes: va después del catálogo y antes de formación.
    if (body or '').strip().lower() not in ('continuemos', 'continuar'):
        return None
    from core.canal.utils_telefono import estudiante_por_telefono

    persona = estudiante_por_telefono(from_tel)
    if persona is not None and persona.estado_chat in (
        'ESPERANDO_CEDULA', 'CONFIRMANDO_DATOS',
    ):
        decision.action = 'cursos'
        return decision
    if abiertos_fn(from_tel):
        _set_modo(sesion, MODO_CURSOS)
        decision.action = 'cursos'
        return decision
    return None


def _resolver_eleccion_raiz(
    decision: SandboxRouteDecision, sesion, eleccion: str | None,
) -> SandboxRouteDecision | None:
    if eleccion == 'menu':
        _set_modo(sesion, MODO_MENU)
        decision.action = 'show_menu'
        return decision
    if eleccion == MODO_AGENTES:
        _set_modo(sesion, MODO_AGENTES)
        decision.action = 'show_agentes'
        return decision
    accion = _MAPA_MODO_ACCION.get(eleccion)
    if accion:
        _set_modo(sesion, eleccion)
        decision.action = accion
        decision.saludo_entrada = True
        return decision
    if eleccion == 'seguir':
        decision.action = 'seguir_curso'
        return decision
    if eleccion == MODO_FORMACION:
        _set_modo(sesion, MODO_FORMACION)
        decision.action = 'show_formacion'
        return decision
    if eleccion == MODO_ASESORIA:
        _set_modo(sesion, MODO_ASESORIA)
        decision.action = 'show_asesoria'
        return decision
    if eleccion == MODO_CURSOS:
        decision.action = 'cursos_bootstrap'
        return decision
    if eleccion == 'saludo' and sesion.modo == MODO_MENU:
        decision.action = 'show_menu'
        return decision
    return None


def resolver_ruta_sandbox(payload: Any) -> SandboxRouteDecision:
    import re

    from_tel, to_tel, body = _extract_from_body(payload)
    body = _body_o_audio_transcrito(payload, body)
    decision = SandboxRouteDecision(
        action='show_menu',
        from_number=to_tel or sandbox_number(),
        telefono_usuario=from_tel,
        es_toque=_es_toque(payload),
    )
    if not from_tel:
        return decision

    sesion = _get_or_create_sesion(from_tel)
    t_low = (body or '').strip().lower()
    if t_low in ('menu', 'menú', 'inicio', 'start', 'hola', 'hi', 'hey', 'buenas', 'buen día', 'buenos días'):
        _set_modo(sesion, MODO_MENU)
        decision.action = 'show_menu'
        return decision

    # Plantilla inicial: habeas ya se cortó arriba. Aquí no abrir "sin curso".
    if _es_boton_inicio_flujo(body):
        res_btn = _resolver_boton_inicio_flujo(decision, sesion, from_tel, body)
        if res_btn is not None:
            return res_btn

    # Dentro del submenú agentes: priorizar 1/2/3 de agentes
    if sesion.modo == MODO_AGENTES:
        return _resolver_modo_agentes(decision, sesion, body)

    if sesion.modo == MODO_ASESORIA:
        return _ruta_asesoria(decision, sesion, body)

    _abiertos_del_mes = importlib.import_module(
        'core.lineas.principal.cursos',
    )._abiertos_del_mes

    seguido = re.fullmatch(r'seguir_(\d+)', (body or '').strip())
    if seguido:
        curso_id = int(seguido.group(1))
        if any(p.curso_id == curso_id for p in _abiertos_del_mes(from_tel)):
            decision.action = 'continuar_curso'
            decision.texto_menu = str(curso_id)
            return decision

    aplicar_ruta_catalogo = importlib.import_module(
        'core.lineas.principal.menu',
    ).aplicar_ruta_catalogo
    if aplicar_ruta_catalogo(decision, sesion, body):
        return decision

    res_continuar = _resolver_continuar_leccion(decision, sesion, from_tel, body, _abiertos_del_mes)
    if res_continuar is not None:
        return res_continuar

    if sesion.modo == MODO_FORMACION and (body or '').strip():
        abiertos = _abiertos_del_mes(from_tel)
        numero = (body or '').strip()
        if len(abiertos) >= 2 and numero.isdigit() and 1 <= int(numero) <= len(abiertos):
            decision.action = 'continuar_curso'
            decision.texto_menu = str(abiertos[int(numero) - 1].curso_id)
            return decision
        decision.action = 'cursos_bootstrap'
        return decision

    if sesion.modo in MODOS_AGENTE and es_comando_reiniciar(body):
        decision.action = sesion.modo
        decision.reset_nat = True
        return decision

    res_raiz = _resolver_eleccion_raiz(decision, sesion, _normalizar_eleccion_raiz(body))
    if res_raiz is not None:
        return res_raiz

    accion_actual = _MAPA_MODO_ACCION.get(sesion.modo)
    if accion_actual:
        decision.action = accion_actual
        return decision
    if sesion.modo == MODO_CURSOS:
        decision.action = 'cursos'
        return decision

    decision.action = 'show_menu'
    return decision


def enviar_texto_sandbox(telefono_usuario: str, from_number: str, texto: str, *, agente: str = 'sandbox_menu') -> dict:
    from core.canal.sandbox_canal import enviar_sandbox

    return enviar_sandbox(
        telefono_usuario,
        texto,
        from_number=from_number,
        canal_evento='whatsapp_sandbox',
        agente_evento=agente,
    )


def _message_id(payload: Any) -> str:
    try:
        return str(payload.get('MessageSid') or '')
    except Exception:
        return ''


def _curso_ya_terminado(telefono: str) -> bool:
    from core.canal.utils_telefono import estudiante_por_telefono

    est = estudiante_por_telefono(telefono)
    return bool(est and (getattr(est, 'estado_onboarding', '') or '') == 'curso_finalizado')


def _asesor_tras_curso(decision: SandboxRouteDecision, from_n: str, body: str = '') -> str:
    """El curso ya cerró: la lista de asesores sí abre, en la línea 1 y en la 2."""
    if decision.action in ('show_agentes', 'show_asesoria', 'repreguntar_asesoria'):
        _set_modo(_get_or_create_sesion(decision.telefono_usuario), MODO_AGENTES)
        try:
            enviar_texto_sandbox(
                decision.telefono_usuario, from_n, TEXTO_AGENTES, agente='sandbox_agentes',
            )
        except Exception:
            logger.exception('sandbox_asesor_tras_curso_fail tel=%s', decision.telefono_usuario)
        return 'handled'
    if decision.action == 'nat' and (decision.reset_nat or decision.saludo_entrada):
        try:
            from core.agentes.sandbox_agentes import presentacion_agente

            if decision.reset_nat:
                marcar_corte_memoria_nat(decision.telefono_usuario)
            enviar_texto_sandbox(
                decision.telefono_usuario,
                from_n,
                presentacion_agente('nat', reinicio=decision.reset_nat),
                agente='sandbox_nat',
            )
        except Exception:
            logger.exception('sandbox_nat_tras_curso_fail tel=%s', decision.telefono_usuario)
        return 'handled'
    if decision.action == 'nat':
        return 'nat'
    if decision.action in ('coach', 'ia_campo', 'ventas', 'finanzas', 'cafe'):
        from core.lineas.principal.asesores import _manejar_agente_extra

        return _manejar_agente_extra(decision, '', '')
    if decision.action == 'entrevistas':
        from core.lineas.principal.despacho import _responder_entrevistas

        return _responder_entrevistas(decision, body, from_n)
    return 'handled'


def _despachar_curso_directo(decision: SandboxRouteDecision, from_n: str, body: str = '') -> str:
    """Línea de curso lineal: sin carrusel ni agentes. Todo el cuerpo va al curso."""
    from core.lineas.variante import TEXTO_LINEA_MODO_TWILIO

    if decision.action in _ACCIONES_ASESOR or decision.action in (
        'nat', 'coach', 'ia_campo', 'ventas', 'finanzas', 'cafe', 'entrevistas',
    ):
        if _curso_ya_terminado(decision.telefono_usuario):
            return _asesor_tras_curso(decision, from_n, body)
        _set_modo(_get_or_create_sesion(decision.telefono_usuario), MODO_MENU)
        try:
            enviar_texto_sandbox(
                decision.telefono_usuario,
                from_n,
                TEXTO_LINEA_MODO_TWILIO,
                agente='sandbox_cursos',
            )
        except Exception:
            logger.exception('sandbox_linea_twilio_fail tel=%s', decision.telefono_usuario)
        return 'handled'
    from core.lineas.cursos_linea import fijar_curso_de_la_linea
    from core.canal.sandbox_canal import phone_id_de_salida
    from core.canal.utils_telefono import estudiante_por_telefono

    fijar_curso_de_la_linea(phone_id_de_salida(), lambda: estudiante_por_telefono(decision.telefono_usuario))
    return 'cursos'


def _respuesta_ficha(payload: Any, from_tel: str, body: str) -> str | None:
    if getattr(settings, 'EKI_ASESORIA_ENTRADA', False):
        from core.lineas.variante import perfil_de

        if not perfil_de().curso_directo:
            from core.lineas.principal.asesores import responder_entrada

            _, to_tel, _ = _extract_from_body(payload)
            try:
                salida = responder_entrada(from_tel, to_tel or sandbox_number(), body)
            except DatabaseError:
                logger.exception('entrada_respuesta_fail tel=%s', from_tel)
                salida = None
            if salida == 'handled':
                return 'handled'
    if not getattr(settings, 'EKI_ASESORIA_CONTEXTO', False):
        return None
    from core.lineas.variante import perfil_de

    if perfil_de().curso_directo:
        return None
    from core.lineas.principal.asesores import responder_ficha

    _, to_tel, _ = _extract_from_body(payload)
    try:
        return responder_ficha(from_tel, to_tel or sandbox_number(), body)
    except DatabaseError:
        logger.exception('ficha_respuesta_fail tel=%s', from_tel)
        return None


def dispatch_sandbox_menu(payload: Any) -> str | None:
    """
    Intercepta el sandbox (Meta) cuando SANDBOX_MENU_ENABLED.

    Returns:
      None — no aplica
      'handled' — respuesta enviada
      'nat' — enrutar a Nat
      'cursos' — enrutar a edu
    """
    if not es_destino_sandbox(payload):
        return None
    from_tel, _, body_habeas = _extract_from_body(payload)
    body_habeas = _body_o_audio_transcrito(payload, body_habeas)
    if from_tel:
        correr_puertas = importlib.import_module('core.conversacion.puertas').correr_puertas
        if correr_puertas(from_tel, body_habeas) == 'handled':
            return 'handled'
        try:
            from core.gamificacion.rachas_linea import registrar_actividad_linea

            registrar_actividad_linea(from_tel)
        except Exception:
            logger.exception('sandbox_racha_fail tel=%s', from_tel)
        if _respuesta_ficha(payload, from_tel, body_habeas) == 'handled':
            return 'handled'
        # Reto final: el flujo del curso atiende el mensaje, no el router de asesoría.
        from core.lineas.principal.reto_guarda import esta_en_reto_final

        if esta_en_reto_final(from_tel):
            return None
    decision = resolver_ruta_sandbox(payload)
    from_n = decision.from_number or sandbox_number()
    _, _, body = _extract_from_body(payload)
    body = _body_o_audio_transcrito(payload, body)

    from core.lineas.variante import perfil_de

    if perfil_de().curso_directo:
        return _despachar_curso_directo(decision, from_n, body)
    despachar = importlib.import_module('core.lineas.principal.despacho').despachar
    return despachar(decision, payload, body, from_n)


_PUERTAS_ATTRS = frozenset({
    '_NO_CONFIRMA_DATOS',
    '_SI_CONFIRMA_DATOS',
    '_aceptar_habeas_y_abrir_menu',
    '_aceptar_habeas_y_pedir_cedula',
    '_avisar_aula_es_twilio',
    '_enviar_confirma_numero',
    '_habeas_listo',
    '_responder_cedula',
    '_responder_confirmacion',
    '_responder_habeas',
    '_responder_optout',
    'abrir_tras_confirmar',
    'alinear_ficha_con_sesion_habeas',
    'correr_puertas',
})

_MENU_ATTRS = frozenset({
    'enviar_catalogo_formacion',
    'enviar_menu_sandbox',
    'responder_catalogo_general',
})

_ASESORES_ATTRS = frozenset({
    'FILAS_AGENTES',
    '_guardar_pregunta_en_memoria',
    '_manejar_agente_extra',
    '_reaccion_espera',
    'enviar_menu_agentes',
    'texto_lista_agentes',
})

_CURSOS_ATTRS = frozenset({
    '_abiertos_del_mes',
    '_entrar_en_progreso',
    '_preguntar_cual_curso',
    '_progresos_del_telefono',
    '_sticky_cursos_solo_si_inscrito_demo',
    '_tiene_curso_abierto',
    'bootstrap_cursos_sandbox',
    'entrar_cursos_inscrito',
    'ofrecer_cursos_en_curso',
})

_PLANES_ATTRS = frozenset({
    'TEXTO_PLAN_SIN_CURSOS',
    'TEXTO_SIN_PLAN',
    'resolver_plan',
    'texto_menu_plan',
    'plan_por_clave',
})


def normalizar_telefono_whatsapp(numero: str) -> str:
    """Misma API que el import estático previo; lazy para no meter nati en el SCC."""
    return importlib.import_module('core.agentes.nati').normalizar_telefono_whatsapp(numero)


def __getattr__(name: str):
    if name in _PUERTAS_ATTRS:
        return getattr(importlib.import_module('core.conversacion.puertas'), name)
    if name in _MENU_ATTRS:
        return getattr(importlib.import_module('core.lineas.principal.menu'), name)
    if name in _ASESORES_ATTRS:
        return getattr(importlib.import_module('core.lineas.principal.asesores'), name)
    if name in _CURSOS_ATTRS:
        return getattr(importlib.import_module('core.lineas.principal.cursos'), name)
    if name in _PLANES_ATTRS:
        return getattr(importlib.import_module('core.canal.planes_linea'), name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')

