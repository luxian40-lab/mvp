"""Salida del webhook Nat: HITL, señal sombra, envío WhatsApp y fotos."""
from __future__ import annotations

import logging

from django.db import DatabaseError

from core.canal.envios import enviar_whatsapp_twilio
from core.models import WhatsappLog

logger = logging.getLogger(__name__)

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)
_ERRORES_ENTREGA_NAT = _ERRORES_HOOK_NAT


def _candidata_hitl(
    *,
    es_saludo: bool,
    msg_normalizado: str,
    routing,
    cliente_nati,
    sesion_comercial,
    telefono_limpio: str,
    consulta: str,
    texto_respuesta: str,
    ctx_agro,
    rag_chunks,
) -> None:
    if (
        es_saludo
        or msg_normalizado in ['asesoria', 'asesoría', 'reiniciar', 'ayuda nat']
        or routing is None
        or routing.modo not in ('tecnico', 'catalogo', 'ambiguo')
    ):
        return
    try:
        import uuid

        from core.agentes.eventos_ia import get_or_create_trace_id
        from core.agentes.knowledge_studio import crear_candidata_hitl

        tid = get_or_create_trace_id()
        trace_uuid = uuid.UUID(tid) if tid else None
        crear_candidata_hitl(
            cliente=cliente_nati,
            sesion=sesion_comercial,
            telefono=telefono_limpio,
            pregunta=consulta,
            respuesta_nati=texto_respuesta,
            contexto_agro=ctx_agro.to_dict() if ctx_agro else {},
            chunks_rag=rag_chunks,
            trace_id=trace_uuid,
        )
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_hitl_candidata_fail')


def _senal_shadow(
    *,
    es_saludo: bool,
    msg_normalizado: str,
    msg_body: str,
    telefono_limpio: str,
    cliente_nati,
    ctx_agro,
) -> None:
    if es_saludo or msg_normalizado in ['asesoria', 'asesoría', 'reiniciar', 'ayuda nat']:
        return
    from core.analitica.senal_oficio import FAMILIAS_POR_OFICIO, asesores_ampliado

    if not asesores_ampliado():
        return
    try:
        from core.analitica.senal_shadow import procesar_senal_shadow_nat
        from core.canal.utils_telefono import estudiante_por_telefono

        est_shadow = estudiante_por_telefono(telefono_limpio)
        procesar_senal_shadow_nat(
            texto=msg_body or '',
            telefono=telefono_limpio,
            cliente=cliente_nati or getattr(est_shadow, 'cliente', None),
            estudiante=est_shadow,
            ctx_agro=ctx_agro,
            familias=FAMILIAS_POR_OFICIO['nat'],
        )
    except _ERRORES_HOOK_NAT:
        logger.debug('senal_shadow hook omitido', exc_info=True)


def _enviar_fotos_producto(
    *, telefono_limpio: str, cliente_nati, texto_respuesta: str, from_number_respuesta: str,
) -> None:
    try:
        from core.bot_comercial.productos_media import (
            enviar_fotos_productos_whatsapp,
            fotos_productos_para_whatsapp,
        )

        fotos = fotos_productos_para_whatsapp(cliente_nati, texto_respuesta, limite=2)
        if not fotos:
            return
        envios = enviar_fotos_productos_whatsapp(
            telefono_limpio,
            fotos,
            from_number=from_number_respuesta,
        )
        for item in envios:
            ok = bool(item.get('success'))
            WhatsappLog.objects.create(
                telefono=telefono_limpio,
                mensaje=(
                    f"[FOTO PRODUCTO] {item.get('nombre', '')}"
                    if ok
                    else f"[FOTO PRODUCTO FALLÓ] {item.get('nombre', '')}: {item.get('response', '')}"
                )[:500],
                mensaje_id=item.get('mensaje_id'),
                tipo='SENT',
                estado='SENT' if ok else 'FAILED',
                agente_usado='BOT_COMERCIAL',
            )
            if not ok:
                logger.warning(
                    'Nat foto producto no enviada | prod=%s | err=%s',
                    item.get('nombre'),
                    item.get('response'),
                )
    except _ERRORES_HOOK_NAT:
        logger.exception('Nat: no se pudieron enviar fotos de producto')


def entregar_respuesta_nat(
    *,
    entrada: dict,
    texto_respuesta: str,
    llevar_entendio: bool,
    consulta: str,
    routing,
    rag_chunks,
) -> None:
    """HITL + sombra + envío + fotos + actualizar sesión. Misma semántica que el cuerpo."""
    from core.bot_comercial.webhook import _actualizar_sesion_comercial

    msg_body = entrada['msg_body']
    telefono_limpio = entrada['telefono_limpio']
    from_number_respuesta = entrada['from_number_respuesta']
    cliente_nati = entrada['cliente_nati']
    sesion_comercial = entrada['sesion_comercial']
    ctx_agro = entrada['ctx_agro']
    es_saludo = entrada['es_saludo']
    msg_normalizado = entrada['msg_normalizado']

    _candidata_hitl(
        es_saludo=es_saludo,
        msg_normalizado=msg_normalizado,
        routing=routing,
        cliente_nati=cliente_nati,
        sesion_comercial=sesion_comercial,
        telefono_limpio=telefono_limpio,
        consulta=consulta,
        texto_respuesta=texto_respuesta,
        ctx_agro=ctx_agro,
        rag_chunks=rag_chunks,
    )
    _senal_shadow(
        es_saludo=es_saludo,
        msg_normalizado=msg_normalizado,
        msg_body=msg_body,
        telefono_limpio=telefono_limpio,
        cliente_nati=cliente_nati,
        ctx_agro=ctx_agro,
    )

    try:
        if llevar_entendio and texto_respuesta:
            from core.agentes.nat_diagnostico import anteponer_entendio

            texto_respuesta = anteponer_entendio(ctx_agro, msg_body, texto_respuesta)
        resultado_envio = enviar_whatsapp_twilio(
            telefono_limpio,
            texto_respuesta,
            from_number=from_number_respuesta,
        )
        if not resultado_envio.get('success'):
            raise RuntimeError(str(resultado_envio.get('response') or 'Error enviando por Twilio'))

        try:
            from core.agentes.eventos_ia import emit_mensaje_enviado

            emit_mensaje_enviado(
                telefono=telefono_limpio,
                texto=texto_respuesta,
                mensaje_id=resultado_envio.get('mensaje_id'),
                cliente=cliente_nati,
                canal='whatsapp_comercial',
                agente='nati',
            )
        except _ERRORES_HOOK_NAT:
            logger.exception('nat_emit_mensaje_enviado_fail')

        WhatsappLog.objects.create(
            telefono=telefono_limpio,
            mensaje=texto_respuesta[:1500],
            mensaje_id=resultado_envio.get('mensaje_id'),
            tipo='SENT',
            agente_usado='BOT_COMERCIAL',
        )
        _enviar_fotos_producto(
            telefono_limpio=telefono_limpio,
            cliente_nati=cliente_nati,
            texto_respuesta=texto_respuesta,
            from_number_respuesta=from_number_respuesta,
        )
        _actualizar_sesion_comercial(
            sesion=sesion_comercial,
            mensaje_usuario=msg_body or consulta,
            respuesta_bot=texto_respuesta,
        )
    except _ERRORES_ENTREGA_NAT as e:
        logger.exception('Error respondiendo bot comercial: %s', e)
