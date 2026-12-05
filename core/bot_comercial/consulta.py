"""Armar la respuesta Nat: saludo, menú, cuota, visión, RAG y catálogo."""
from __future__ import annotations

import logging

from django.conf import settings
from django.db import DatabaseError

logger = logging.getLogger(__name__)

_ERRORES_HOOK_NAT = (DatabaseError, ImportError, OSError, RuntimeError, TypeError, ValueError)


def _respuesta_saludo(cliente_nati) -> str:
    from core.agentes.nati import armar_saludo_inicial
    from core.agentes.sandbox_agentes import agronomo_sin_nombre_activo, presentacion_agente

    if agronomo_sin_nombre_activo():
        return presentacion_agente('nat')
    return armar_saludo_inicial(cliente_nati)


def _respuesta_menu(cliente_nati, ctx_agro) -> str:
    from core.agentes.nati import armar_saludo_menu

    try:
        from core.agentes.nat_diagnostico import reiniciar_diagnostico

        reiniciar_diagnostico(ctx_agro)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_reiniciar_diagnostico_fail')
    return armar_saludo_menu(cliente_nati)


def _diagnostico_previo(entrada: dict, diagnostico_vision: str, vision_util: bool):
    """Devuelve (texto_respuesta|None, llevar_entendio)."""
    msg_body = entrada['msg_body']
    ctx_agro = entrada['ctx_agro']
    texto_respuesta = None
    llevar_entendio = False
    try:
        from core.agentes.nat_diagnostico import (
            dano_presente,
            es_orientacion,
            siguiente_pregunta_diagnostico,
        )

        pregunta_diag = siguiente_pregunta_diagnostico(
            ctx_agro,
            msg_body,
            tiene_imagen=bool(diagnostico_vision),
        )
        if pregunta_diag and vision_util:
            texto_respuesta = (
                f"{diagnostico_vision.strip()}\n\n{pregunta_diag.strip()}"
            )
            llevar_entendio = True
        elif pregunta_diag:
            texto_respuesta = pregunta_diag
            llevar_entendio = True
        elif vision_util and not (msg_body or '').strip():
            pass
        elif es_orientacion(msg_body) and not dano_presente(msg_body):
            llevar_entendio = True
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_diagnostico_previo_fail')
    return texto_respuesta, llevar_entendio


def _precios_y_rag_vectorial(entrada: dict, consulta: str, cliente_ids_consulta: list):
    """Devuelve (contexto_rag, rag_chunks, contexto_precios_db)."""
    from core.agentes.rag_comercial_manager import rag_comercial_manager
    from core.bot_comercial.webhook import (
        _call_with_timeout,
        _contexto_fallback_desde_documentos,
    )
    from core.campanas.catalogo_precios import (
        buscar_precios,
        es_consulta_catalogo,
        formatear_contexto_precios,
    )

    cliente_nati = entrada['cliente_nati']
    canal_rag = entrada['canal_rag']
    contexto_rag = ''
    rag_chunks: list = []
    contexto_precios_db = ''
    if es_consulta_catalogo(consulta) and cliente_ids_consulta:
        productos_precio = buscar_precios(
            [i for i in cliente_ids_consulta if i != 0] or cliente_ids_consulta,
            consulta,
        )
        if productos_precio:
            contexto_precios_db = formatear_contexto_precios(productos_precio)
            logger.info(
                "💰 Precios Postgres | hits=%s | clientes=%s",
                len(productos_precio),
                cliente_ids_consulta,
            )

    if rag_comercial_manager.disponible and getattr(settings, 'BOT_COMERCIAL_RAG_VECTORIAL', True):
        canales_consulta = []
        for c in [canal_rag, 'bot_comercial']:
            if c and c not in canales_consulta:
                canales_consulta.append(c)
        rag_max = int(getattr(settings, 'BOT_COMERCIAL_RAG_MAX_CHARS', 1200) or 1200)
        rag_max = max(400, min(rag_max, 2500))
        try:
            top_k = int(getattr(settings, 'BOT_COMERCIAL_RAG_TOP_K', 4) or 4)
        except (TypeError, ValueError):
            top_k = 4
        top_k = max(2, min(top_k, 12))
        rag_timeout = int(getattr(settings, 'BOT_COMERCIAL_RAG_QUERY_TIMEOUT', 55) or 55)
        rag_timeout = max(20, min(rag_timeout, 120))

        def _buscar_rag_vectorial():
            ctx, chunks = '', []
            for canal in canales_consulta:
                rag_result = rag_comercial_manager.obtener_contexto_varios_clientes(
                    cliente_ids_consulta,
                    canal,
                    consulta,
                    max_chars=rag_max,
                    top_k_por_scope=top_k,
                    retornar_chunks=True,
                )
                ctx, chunks = rag_result
                if ctx:
                    logger.info(
                        "🧠 RAG comercial unificado | canal=%s | contexto_chars=%s | clientes=%s",
                        canal,
                        len(ctx),
                        cliente_ids_consulta,
                    )
                    try:
                        from core.agentes.eventos_ia import emit_rag_query_executed

                        emit_rag_query_executed(
                            pregunta=consulta,
                            cliente=cliente_nati,
                            canal='whatsapp_comercial',
                            chunks_count=len(chunks),
                            contexto_chars=len(ctx),
                            chunks=chunks,
                            metadata={'origen': 'rag_comercial', 'canal_rag': canal},
                        )
                    except _ERRORES_HOOK_NAT:
                        logger.exception('nat_emit_rag_fail')
                    break
            return ctx, chunks

        try:
            rag_result = _call_with_timeout(
                _buscar_rag_vectorial, rag_timeout, 'RAG vectorial',
            )
            if rag_result is None:
                contexto_rag, rag_chunks = '', []
            else:
                contexto_rag, rag_chunks = rag_result
        except (ImportError, OSError, RuntimeError, TypeError, ValueError):
            logger.exception(
                "Nat RAG vectorial falló; se continúa con fallback liviano (evitar SIGKILL)"
            )
            contexto_rag = ''
            rag_chunks = []

    if not contexto_rag and getattr(settings, 'BOT_COMERCIAL_RAG_FILE_FALLBACK', True):
        rag_fb = int(getattr(settings, 'BOT_COMERCIAL_RAG_MAX_CHARS', 1200) or 1200)
        rag_fb = max(400, min(rag_fb, 2000))
        fb_docs = int(getattr(settings, 'BOT_COMERCIAL_RAG_FALLBACK_MAX_DOCS', 1) or 1)
        fb_rows = int(getattr(settings, 'BOT_COMERCIAL_RAG_FALLBACK_XLSX_ROWS', 400) or 400)
        try:
            contexto_rag = _contexto_fallback_desde_documentos(
                cliente_ids=cliente_ids_consulta,
                pregunta=consulta,
                max_chars=rag_fb,
                max_docs=max(1, min(fb_docs, 2)),
                xlsx_max_rows=max(100, min(fb_rows, 500)),
            )
            if contexto_rag:
                logger.info("🧠 RAG fallback documental usado | contexto_chars=%s", len(contexto_rag))
        except (ImportError, OSError, RuntimeError, TypeError, ValueError):
            logger.exception("Nat RAG fallback documental falló")
    return contexto_rag, rag_chunks, contexto_precios_db


def _rutar_y_web(entrada: dict, consulta: str, diagnostico_vision: str,
                 contexto_rag: str, rag_chunks: list, contexto_precios_db: str):
    """Agrosavia + precios + routing + web. Devuelve (contexto_rag, contexto_web, routing, agrosavia_meta)."""
    from core.agentes.nati import org_tiene_catalogo_productos
    from core.bot_comercial.webhook import _contexto_fallback_web_agro

    cliente_nati = entrada['cliente_nati']
    ctx_agro = entrada['ctx_agro']
    contexto_web = ''
    agrosavia_meta = {}
    try:
        from core.analitica.agrosavia_connector import enriquecer_contexto_con_agrosavia

        contexto_rag, agrosavia_meta = enriquecer_contexto_con_agrosavia(
            consulta,
            contexto_rag or '',
        )
    except _ERRORES_HOOK_NAT:
        logger.exception('Nat Agrosavia live falló; se continúa sin esa fuente')
        agrosavia_meta = {}

    if contexto_precios_db:
        contexto_rag = (
            f"{contexto_precios_db}\n\n{contexto_rag}".strip()
            if contexto_rag
            else contexto_precios_db
        )

    from core.agentes.nat_router import decidir_routing_nat

    routing = decidir_routing_nat(
        consulta,
        rag_chunks=rag_chunks,
        tiene_rag_texto=bool(contexto_rag),
        contexto_rag_chars=len(contexto_rag or ''),
        ctx_agro=ctx_agro,
        diagnostico_vision=diagnostico_vision,
        sin_catalogo_productos=not org_tiene_catalogo_productos(cliente_nati),
    )
    logger.info(
        "🧭 Nat routing | modelo=%s modo=%s razon=%s web=%s sim=%s",
        routing.modelo,
        routing.modo,
        routing.razon,
        routing.usar_web,
        routing.rag_max_similitud,
    )

    if routing.usar_web and not contexto_web:
        from core.agentes.nati import buscar_en_web_colombia

        contexto_web = buscar_en_web_colombia(
            consulta, cliente=cliente_nati,
        ) or _contexto_fallback_web_agro(
            pregunta=consulta,
            max_chars=1800,
        )
        if contexto_web:
            logger.info("🌐 Web complementaria (RAG débil/ausente) | chars=%s", len(contexto_web))
    return contexto_rag, contexto_web, routing, agrosavia_meta


def _buscar_rag_y_web(entrada: dict, consulta: str, diagnostico_vision: str):
    """Devuelve (contexto_rag, contexto_web, rag_chunks, routing, agrosavia_meta)."""
    from core.agentes.nati import armar_cliente_ids_rag

    cliente_ids_consulta = armar_cliente_ids_rag(entrada['cliente_nati'])
    contexto_rag, rag_chunks, contexto_precios_db = _precios_y_rag_vectorial(
        entrada, consulta, cliente_ids_consulta,
    )
    contexto_rag, contexto_web, routing, agrosavia_meta = _rutar_y_web(
        entrada, consulta, diagnostico_vision,
        contexto_rag, rag_chunks, contexto_precios_db,
    )
    return contexto_rag, contexto_web, rag_chunks, routing, agrosavia_meta


def _respuesta_consulta_libre(entrada: dict) -> dict:
    """Camino cuota → visión → RAG → catálogo."""
    from core.bot_comercial.webhook import (
        _bot_comercial_diagnosticar_imagen,
        _bot_comercial_respuesta_catalogo,
    )
    from core.bot_comercial.vision import es_analisis_vision_util

    telefono_limpio = entrada['telefono_limpio']
    msg_body = entrada['msg_body']
    num_media = entrada['num_media']
    media_type = entrada['media_type']
    media_url = entrada['media_url']
    cliente_nati = entrada['cliente_nati']
    sesion_comercial = entrada['sesion_comercial']
    bloque_contexto_agro = entrada['bloque_contexto_agro']
    ctx_agro = entrada['ctx_agro']
    historial_chat = entrada['historial_chat']

    try:
        from core.agentes.nat_cuota import evaluar_cuota_nat, mensaje_cuota_agotada

        cuota_excedida, cuota_usados, cuota_max = evaluar_cuota_nat(telefono_limpio)
    except _ERRORES_HOOK_NAT:
        logger.exception('nat_cuota_fail')
        cuota_excedida, cuota_usados, cuota_max = False, 0, 0
    if cuota_excedida:
        logger.info(
            'Nat cuota agotada | tel=%s | usados=%s | max=%s',
            telefono_limpio,
            cuota_usados,
            cuota_max,
        )
        return {
            'texto_respuesta': mensaje_cuota_agotada(usados=cuota_usados, max_q=cuota_max),
            'llevar_entendio': False,
            'consulta': msg_body or 'Necesito asesoría agrícola',
            'rag_chunks': [],
            'routing': None,
        }

    diagnostico_vision = ''
    if num_media > 0 and media_type.startswith('image') and media_url:
        diagnostico_vision = _bot_comercial_diagnosticar_imagen(
            media_url, media_type, cliente=cliente_nati,
        )
    vision_util = es_analisis_vision_util(diagnostico_vision)
    consulta = msg_body or 'Necesito asesoría agrícola'
    if vision_util:
        consulta = f"{consulta}\n\nDiagnóstico preliminar imagen: {diagnostico_vision}"

    texto_respuesta, llevar_entendio = _diagnostico_previo(
        entrada, diagnostico_vision, vision_util,
    )
    rag_chunks: list = []
    routing = None
    if texto_respuesta is None:
        contexto_rag, contexto_web, rag_chunks, routing, agrosavia_meta = _buscar_rag_y_web(
            entrada, consulta, diagnostico_vision,
        )
        texto_respuesta = _bot_comercial_respuesta_catalogo(
            pregunta=consulta,
            contexto_rag=contexto_rag,
            diagnostico_vision=diagnostico_vision,
            contexto_web=contexto_web,
            historial_chat=historial_chat,
            cliente=cliente_nati,
            sesion_comercial=sesion_comercial,
            bloque_contexto_agro=bloque_contexto_agro,
            routing=routing,
            rag_chunks=rag_chunks,
            ctx_agro=ctx_agro,
            agrosavia_meta=agrosavia_meta,
        )
    return {
        'texto_respuesta': texto_respuesta,
        'llevar_entendio': llevar_entendio,
        'consulta': consulta,
        'rag_chunks': rag_chunks,
        'routing': routing,
    }


def armar_respuesta_nat(entrada: dict) -> dict:
    """Saludo / menú / consulta. Dict con texto_respuesta, llevar_entendio, consulta, rag_chunks, routing."""
    if entrada['es_saludo']:
        return {
            'texto_respuesta': _respuesta_saludo(entrada['cliente_nati']),
            'llevar_entendio': False,
            'consulta': entrada['msg_body'] or 'Necesito asesoría agrícola',
            'rag_chunks': [],
            'routing': None,
        }
    if entrada['msg_normalizado'] in ['asesoria', 'asesoría', 'reiniciar', 'ayuda nat']:
        return {
            'texto_respuesta': _respuesta_menu(entrada['cliente_nati'], entrada['ctx_agro']),
            'llevar_entendio': False,
            'consulta': entrada['msg_body'] or 'Necesito asesoría agrícola',
            'rag_chunks': [],
            'routing': None,
        }
    return _respuesta_consulta_libre(entrada)
