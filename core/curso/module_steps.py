"""Pasos internos por módulo (entrega progresiva por WhatsApp)."""
from __future__ import annotations

import importlib
import logging
import re
from typing import TYPE_CHECKING, Optional

from core.curso.reglas_modulo import (  # noqa: F401
    _letra_correcta_eval_opciones,
    _opciones_dict,
    _paso_form_cuenta_como_microcontenido,
    _paso_form_marcado_borrar,
    _post_tiene_clase_simple,
    cuenta_microcontenidos_desde_formset,
    cuenta_microcontenidos_efectivos,
    cuenta_microcontenidos_modulo,
    cuenta_secciones_en_post,
    cuenta_secciones_modulo,
    ids_pasos_marcados_borrar,
    modulo_requiere_contenido_texto,
    paso_contenido_con_mc_como_eval,
    validar_contenido_modulo,
)

if TYPE_CHECKING:
    from core.models import Estudiante, Modulo, PasoModulo, ProgresoEstudiante

# Nombre público estable tras reexport core.module_steps → core.curso.module_steps.
logger = logging.getLogger('core.module_steps')

# Entre secciones y al cerrar el módulo: el envío lo vuelve botón «Continuemos».
MARCADOR_BOTON_CONTINUEMOS = importlib.import_module(
    'core.conversacion.avance_whatsapp',
).MARCADOR_BOTON_CONTINUEMOS

MSG_LISTO_ABRIR_SIGUIENTE_BLOQUE = MARCADOR_BOTON_CONTINUEMOS
MSG_LISTO_CONTINUAR_EN_MODULO = MARCADOR_BOTON_CONTINUEMOS
MSG_LISTO_FIN_PASOS_MODULO = MARCADOR_BOTON_CONTINUEMOS

_mm = importlib.import_module('core.conversacion.multimsg')
MULTI_MSG = _mm.MULTI_MSG
partes_multimsg = _mm.partes_multimsg
partir_sep = _mm.partir_sep
_rt = importlib.import_module('core.conversacion.response_templates')
MENSAJE_CAPTION_SOLO_MEDIA = _rt.MENSAJE_CAPTION_SOLO_MEDIA
parte_mensaje_con_media = _rt.parte_mensaje_con_media

# Tras acertar evaluación de paso: un solo bubble (feedback + CTA) evita que WhatsApp
# entregue antes el texto corto de *listo* que el feedback más largo.
_CTA_LISTO_SIGUIENTE_MATERIAL_EVAL = MARCADOR_BOTON_CONTINUEMOS


def mensaje_exito_eval_opciones_con_cta_listo(feedback_correcto_crudo: Optional[str]) -> str:
    raw = (feedback_correcto_crudo or '').strip()
    if not raw:
        raw = '✅ ¡Muy bien! Seguimos.'
    partes_fb = [p.strip() for p in partir_sep(raw) if p.strip()]
    cuerpo = '\n\n'.join(partes_fb) if partes_fb else raw
    return f'{cuerpo}\n\n{_CTA_LISTO_SIGUIENTE_MATERIAL_EVAL}'


def mensaje_incorrecto_eval_opciones_con_cta_listo(feedback_incorrecto: str) -> str:
    """Tras fallar A–D la pregunta ya se cerró: feedback + correcta + CTA en un bubble."""
    raw = (feedback_incorrecto or '').strip()
    if not raw:
        raw = '❌ *No es esa.*'
    return f'{raw}\n\n{_CTA_LISTO_SIGUIENTE_MATERIAL_EVAL}'


def _respuesta_cola_tras_avanzar_eval_opc(
    estudiante: Estudiante,
    progreso: ProgresoEstudiante,
    paso: PasoModulo,
    n: int,
    es_acierto: bool,
    head_override: Optional[str] = None,
) -> str:
    """
    Construye respuesta tras avanzar paso_actual_modulo y limpiar flags de evaluación.
    `paso` es el PasoModulo de evaluación que se acaba de cerrar.
    """
    if progreso.paso_actual_modulo > n:
        from core.conversacion.response_templates import get_response_for_intent

        tail = get_response_for_intent(
            'continuar_leccion',
            estudiante.nombre or 'Estudiante',
            estudiante_id=estudiante.id,
            mensaje_original='listo',
            _saltar_bloque_pasos_internos=True,
            _bypass_anti_duplicado=True,
        )
        if es_acierto:
            head = head_override or (paso.feedback_correcto or '').strip() or '✅ ¡Muy bien! Seguimos.'
        else:
            head = head_override or '📚 Seguimos con el curso.'
        if tail and tail.startswith(MULTI_MSG):
            resto = partes_multimsg(tail)
            bloques = [p for p in resto if p]
            return unir_multimsg([head] + bloques) if bloques else unir_multimsg([head])
        partes = [head]
        if tail:
            partes.append(tail)
        return unir_multimsg(partes)
    if es_acierto:
        if head_override:
            return unir_multimsg([head_override, _CTA_LISTO_SIGUIENTE_MATERIAL_EVAL])
        return '[MULTI_MSG]' + mensaje_exito_eval_opciones_con_cta_listo(paso.feedback_correcto)
    return '[MULTI_MSG]' + mensaje_incorrecto_eval_opciones_con_cta_listo(head_override or '')


# Mensaje al estudiante si modo "pasos" quedó mal configurado (sin filas PasoModulo activas).
FALLBACK_MODULO_PASOS_SIN_PASOS = (
    '📚 Estamos organizando el contenido de esta unidad. '
    'Intente de nuevo en unos minutos. Pulse continuar, para seguir aprendiendo.\n\n'
    + MARCADOR_BOTON_CONTINUEMOS
)


def modulo_usa_pasos(modulo: Optional[Modulo], progreso: Optional[ProgresoEstudiante] = None) -> bool:
    """
    True si el flujo WhatsApp debe usar pasos internos (PasoModulo).
    - modo 'pasos'  → True aunque no haya pasos (el operador debe corregir; ver fallback).
    - modo 'legacy' → False aunque existan pasos en BD
    - modo 'auto'   → True solo si hay al menos un PasoModulo activo

    Con ``progreso`` y ``EKI_CURSO_VERSIONES``, el modo sale del ensamblado anclado.
    """
    if not modulo:
        return False
    from core.models import Modulo

    modo = getattr(modulo, 'modo_entrega', None) or Modulo.MODO_ENTREGA_AUTO
    if progreso is not None:
        from core.cursos.autoria.lectura_entrega import modo_entrega_modulo_para_entrega

        modo = modo_entrega_modulo_para_entrega(progreso, modulo)
    if modo == Modulo.MODO_ENTREGA_PASOS:
        return True
    if modo == Modulo.MODO_ENTREGA_LEGACY:
        return False
    return pasos_activos_qs(modulo, progreso=progreso).exists()


def log_y_mensaje_modo_pasos_sin_pasos(modulo: Modulo, contexto: str) -> str:
    """Log operativo 🔧; devuelve texto seguro para el estudiante."""
    logger.warning(
        '🔧 [pasos] modo_entrega=pasos sin pasos activos | modulo_id=%s ctx=%s',
        modulo.id,
        contexto,
    )
    return FALLBACK_MODULO_PASOS_SIN_PASOS


def pasos_activos_qs(modulo: Modulo, progreso: Optional[ProgresoEstudiante] = None):
    """Pasos activos. Con cohorte versionada, el set activo sale del ensamblado."""
    from django.db.models import Case, When

    from core.models import PasoModulo

    vivo = (
        PasoModulo.objects.filter(modulo=modulo, activo=True, seccion__activa=True)
        .select_related('seccion')
        .order_by('orden', 'id')
    )
    if progreso is None:
        return vivo

    from core.cursos.autoria.lectura_entrega import ensamblado_de_progreso, modulo_en_ensamblado

    snap = ensamblado_de_progreso(progreso)
    fila = modulo_en_ensamblado(snap, getattr(modulo, 'id', None))
    if fila is None:
        return vivo

    ids: list[int] = []
    for sec in fila.get('secciones') or []:
        if not sec.get('activa', True):
            continue
        for paso in sec.get('pasos') or []:
            if paso.get('activo') and paso.get('id') is not None:
                ids.append(int(paso['id']))
    if not ids:
        return PasoModulo.objects.none()
    orden = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(ids)])
    return (
        PasoModulo.objects.filter(pk__in=ids)
        .select_related('seccion')
        .order_by(orden)
    )


def modulo_tiene_pasos_activos(modulo: Optional[Modulo]) -> bool:
    """True si hay al menos un PasoModulo activo en BD (no usa modo_entrega)."""
    if not modulo:
        return False
    return pasos_activos_qs(modulo).exists()


def texto_legacy_whatsapp(
    modulo: Optional[Modulo],
    progreso: Optional[ProgresoEstudiante] = None,
) -> str:
    """Dump de Modulo.contenido solo si el módulo NO usa pasos internos."""
    if not modulo:
        return ''
    if modulo_usa_pasos(modulo, progreso=progreso):
        return ''
    if progreso is not None:
        from core.cursos.autoria.lectura_entrega import ensamblado_de_progreso, modulo_en_ensamblado

        snap = ensamblado_de_progreso(progreso)
        fila = modulo_en_ensamblado(snap, getattr(modulo, 'id', None))
        if fila is not None:
            return (fila.get('contenido') or '').strip()
    return (getattr(modulo, 'contenido', None) or '').strip()


def reset_progreso_pasos_modulo(progreso: ProgresoEstudiante, save: bool = True) -> None:
    progreso.paso_actual_modulo = 1
    progreso.esperando_respuesta_evaluacion_paso = False
    progreso.paso_evaluacion_paso = None
    if save:
        progreso.save(
            update_fields=[
                'paso_actual_modulo',
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
            ]
        )


def anular_checkpoint_por_modulo_ya_cerrado(
    estudiante, progreso, modulo, n_pasos: int, modulo_ya_completado: bool
) -> bool:
    """True si un módulo ya cerrado debe anular el reto.

    El cierre automático del último paso puede marcar el módulo y dejar el
    puntero en el último paso sin que el reto se haya planteado. Eso no anula:
    el próximo Continuar abre el checkpoint.
    """
    if not modulo_ya_completado:
        return False
    from core.models import EstudianteEventoAprendizaje

    reto_ya = EstudianteEventoAprendizaje.objects.filter(
        estudiante=estudiante,
        modulo=modulo,
        tipo=EstudianteEventoAprendizaje.TIPO_RETO_PLANTEADO,
    ).exists()
    en_agente = (getattr(estudiante, 'estado_onboarding', None) or '') in (
        'esperando_respuesta_asistente',
        'esperando_respuesta_reto',
    )
    if (
        n_pasos > 0
        and (getattr(progreso, 'paso_actual_modulo', None) or 0) <= n_pasos
        and not reto_ya
        and not en_agente
    ):
        return False
    return True


def cerrar_modulo_tras_ultimo_paso_si_aplica(
    progreso: ProgresoEstudiante, modulo: Modulo
) -> bool:
    """
    Tras entregar el último paso activo: si no hay PreguntaModulo ni examen,
    cierra el módulo (ModuloCompletado) y deja el puntero listo (siguiente m/p1
    o clamp al último activo). Evita OOB paso > n esperando otro Continuar.

    No entrega contenido del siguiente módulo (eso lo hace el próximo Continuar).
    Con pregunta/examen: no toca; Continuar muestra el mini-examen.
    """
    from django.conf import settings
    from django.utils import timezone

    if not getattr(settings, 'PASOS_AUTO_CERRAR_MODULO_SIN_PREGUNTA', True):
        return False
    if not modulo or not progreso:
        return False
    n = pasos_activos_qs(modulo, progreso=progreso).count()
    idx = progreso.paso_actual_modulo or 0
    if n <= 0 or idx <= n:
        return False
    if getattr(progreso, 'esperando_respuesta_evaluacion_paso', False):
        return False
    from core.conversacion.pregunta_handler import tiene_pregunta_modulo

    if tiene_pregunta_modulo(modulo) or bool(
        getattr(modulo, 'examen_obligatorio', False)
    ):
        return False

    from core.curso.helpers_examenes import es_modulo_checkpoint_reto_ia
    from core.curso.modulo_publicacion import total_modulos_publicados_wa

    usar_ia = bool(getattr(getattr(progreso, 'curso', None), 'usar_agentes_ia', True))
    es_checkpoint = es_modulo_checkpoint_reto_ia(
        modulo, total_modulos_publicados_wa(progreso.curso), usar_ia
    )

    from core.models import ModuloCompletado
    from core.curso.modulo_publicacion import siguiente_modulo_publicado_wa

    ModuloCompletado.objects.get_or_create(progreso=progreso, modulo=modulo)
    # El contrato cierra el módulo al último paso. Si ese módulo tiene agentes,
    # el puntero no salta: el próximo Continuar abre Compañero y Formador.
    siguiente = None
    if not es_checkpoint:
        siguiente = siguiente_modulo_publicado_wa(
            progreso.curso, modulo, progreso=progreso
        )
    fields = [
        'paso_actual_modulo',
        'esperando_respuesta_evaluacion_paso',
        'paso_evaluacion_paso',
    ]
    progreso.esperando_respuesta_evaluacion_paso = False
    progreso.paso_evaluacion_paso = None
    if siguiente is not None:
        progreso.modulo_actual = siguiente
        progreso.paso_actual_modulo = 1
        fields.append('modulo_actual')
    else:
        progreso.paso_actual_modulo = n
    if hasattr(progreso, 'fecha_ultimo_avance'):
        progreso.fecha_ultimo_avance = timezone.now()
        fields.append('fecha_ultimo_avance')
    progreso.save(update_fields=fields)
    logger.info(
        '📚 [pasos] auto-cierre sin pregunta | est=%s mod=%s -> %s',
        progreso.estudiante_id,
        getattr(modulo, 'id', None),
        (
            f'm{getattr(siguiente, "numero", None)} p1'
            if siguiente is not None
            else f'fin clamp p={n}'
        ),
    )
    return True


def _append_cta_tras_avance_bloque(
    partes: list[str],
    progreso: ProgresoEstudiante,
    modulo: Modulo,
    qs: list,
    n: int,
    batch_orig: list,
    curso,
) -> bool:
    """CTA / eval siguiente / auto-cierre tras avanzar el puntero del bloque."""
    if progreso.paso_actual_modulo <= n:
        sig_idx = progreso.paso_actual_modulo
        siguiente_es_eval = False
        if 1 <= sig_idx <= len(qs):
            siguiente_es_eval = qs[sig_idx - 1].es_evaluacion
        otro_bloque = False
        if 1 <= sig_idx <= len(qs):
            try:
                secs_cerradas = {p.seccion_id for p in batch_orig if p.seccion_id}
                next_sec_id = qs[sig_idx - 1].seccion_id
                otro_bloque = bool(
                    secs_cerradas and next_sec_id and next_sec_id not in secs_cerradas
                )
            except (IndexError, AttributeError):
                otro_bloque = False
        if siguiente_es_eval:
            p_ev = qs[sig_idx - 1]
            partes.extend(partes_mensaje_paso(p_ev, curso, progreso=progreso))
            progreso.esperando_respuesta_evaluacion_paso = True
            progreso.paso_evaluacion_paso = p_ev
            progreso.paso_actual_modulo = sig_idx
            progreso.save(
                update_fields=[
                    'esperando_respuesta_evaluacion_paso',
                    'paso_evaluacion_paso',
                    'paso_actual_modulo',
                ]
            )
            logger.warning(
                '📚 [pasos] recuperación: evaluación incluida en el mismo envío '
                '(hueco entre secciones) | paso_id=%s sig_idx=%s',
                p_ev.id,
                sig_idx,
            )
        elif otro_bloque:
            partes.append(MSG_LISTO_ABRIR_SIGUIENTE_BLOQUE)
        else:
            partes.append(MSG_LISTO_CONTINUAR_EN_MODULO)
        return False
    cerro = cerrar_modulo_tras_ultimo_paso_si_aplica(progreso, modulo)
    progreso.refresh_from_db()
    from core.conversacion.avance_whatsapp import CTX_FIN_ENTREGA_MODULO, resolver_cta_listo

    partes.append(
        resolver_cta_listo(progreso.estudiante, progreso.curso, CTX_FIN_ENTREGA_MODULO)
    )
    return bool(cerro)


def _split_media_caption_y_rest(contenido: str) -> tuple[str, str]:
    """
    Primera línea o párrafo → caption junto al video; el resto va después del [DELAY].
    Un solo párrafo → caption vacío: todo el texto va en el mismo bloque que [MEDIA:] (ver partes_mensaje_paso).
    """
    t = (contenido or '').strip()
    if not t:
        return '', ''
    if '\n\n' in t:
        first, rest = t.split('\n\n', 1)
        return first.strip(), rest.strip()
    if '\n' in t:
        first, rest = t.split('\n', 1)
        return first.strip(), rest.strip()
    return '', t


def _suffix_evaluacion_paso(paso: PasoModulo) -> str:
    from core.models import PasoModulo

    parts: list[str] = []
    if paso.tipo == PasoModulo.TIPO_EVAL_OPC or paso_contenido_con_mc_como_eval(paso):
        opts = _opciones_dict(paso)
        lines = [f"🔹 *{k}*) {opts[k]}" for k in ('A', 'B', 'C', 'D') if k in opts]
        if lines:
            parts.append("\n\n" + "\n".join(lines))
        else:
            logger.warning(
                '📚 [pasos] paso evaluación sin opciones A–D visibles | paso_id=%s tipo=%s',
                paso.id,
                paso.tipo,
            )
        parts.append(
            "\n\n💡 Responda con la letra de la opción correcta (*A*, *B*, *C* o *D*)."
        )
    elif paso.tipo == PasoModulo.TIPO_EVAL_ABIERTA:
        parts.append("\n\n✍️ Envía tu respuesta en un mensaje. La facilitadora la calificará.")
    elif paso.tipo in (PasoModulo.TIPO_RETO, PasoModulo.TIPO_ENTREGA):
        parts.append(
            "\n\n📎 Envíe su respuesta. Cuando termine, pulse continuar, para seguir aprendiendo.\n\n"
            + MARCADOR_BOTON_CONTINUEMOS
        )
    return ''.join(parts)


_RE_LETRA_EVAL = re.compile(
    r'^(?:(?:la|el|es|opcion|letra|respuesta)\s+){0,4}([abcd])\s*(?:$|[).:\-])'
)


def letra_respuesta_eval(texto_crudo: str) -> str:
    """Letra A–D si el mensaje es una respuesta clara («b», «B) Dos», «la b»). Si no, vacío."""
    import unicodedata

    raw = unicodedata.normalize('NFKD', (texto_crudo or '').lower())
    raw = ''.join(c for c in raw if not unicodedata.combining(c))
    raw = raw.replace('*', '').replace('_', '').strip()
    m = _RE_LETRA_EVAL.match(raw)
    return m.group(1).upper() if m else ''


def _feedback_incorrecto_paso_estilo_mini(paso: PasoModulo, letra_usuario: str) -> str:
    """Mensaje al fallar: feedback del admin (o uno corto) y siempre la respuesta correcta."""
    letra_ok = _letra_correcta_eval_opciones(paso)
    opts = _opciones_dict(paso)
    texto_ok = opts.get(letra_ok, '') if letra_ok else ''
    if letra_ok and texto_ok:
        correcto = f"✅ La respuesta correcta es: *{letra_ok})* {texto_ok}"
    elif letra_ok:
        correcto = f"✅ La respuesta correcta es la *{letra_ok}*."
    else:
        correcto = ''
    cabeza = (paso.feedback_incorrecto or '').strip() or '❌ *No es esa.*'
    return '\n\n'.join(p for p in (cabeza, correcto) if p)


def formatear_texto_paso(
    paso: PasoModulo,
    curso,
    progreso: Optional[ProgresoEstudiante] = None,
) -> str:
    """
    Texto que vería el estudiante en un solo mensaje (sin media o para depuración).
    No incluye el título del paso ni el de la sección: son referencia interna en admin.
    """
    if progreso is not None:
        from core.cursos.autoria.lectura_entrega import contenido_paso_para_entrega

        body = (contenido_paso_para_entrega(progreso, paso) or '').strip()
    else:
        body = (paso.contenido or '').strip()
    return (body + _suffix_evaluacion_paso(paso)).strip()


def partes_mensaje_paso(
    paso: PasoModulo,
    curso,
    progreso: Optional[ProgresoEstudiante] = None,
) -> list[str]:
    """
    Bloques para MULTI_MSG.
    Con media: primero adjunto con caption mínimo; el texto del paso (y la evaluación) va después del [DELAY].
    Si el contenido tiene dos párrafos (\\n\\n o \\n), el primero puede ir como caption junto al video.
    """
    url = (paso.media_url or '').strip()
    if progreso is not None:
        from core.cursos.autoria.lectura_entrega import contenido_paso_para_entrega

        body = (contenido_paso_para_entrega(progreso, paso) or '').strip()
    else:
        body = (paso.contenido or '').strip()
    tail = _suffix_evaluacion_paso(paso)
    if url and getattr(paso, 'pk', None):
        from core.curso.media_encode_async import estado_encode_paso

        enc = estado_encode_paso(paso.pk, paso=paso)
        if enc and enc.get('status') in ('pending', 'running'):
            logger.warning(
                '📚 [pasos] omitiendo media en encode | paso_id=%s',
                getattr(paso, 'id', None),
            )
            url = ''
    if url and getattr(paso, 'media_wa_apto', None) is False:
        logger.warning(
            '📚 [pasos] omitiendo media no apta WA | paso_id=%s',
            getattr(paso, 'id', None),
        )
        url = ''
    if not url:
        msg = (body + tail).strip()
        return [msg] if msg else []
    caption, rest = _split_media_caption_y_rest(body)
    if caption:
        bloque_media = parte_mensaje_con_media(url, caption)
        after = (rest + tail).strip()
    elif body:
        bloque_media = parte_mensaje_con_media(url, body)
        after = tail.strip()
    else:
        # Media sin texto: el adjunto va solo. Los títulos de paso/sección son
        # referencia interna (suelen ser «001.mp4») y no deben salir a WhatsApp.
        bloque_media = parte_mensaje_con_media(url)
        after = tail.strip()
    partes: list[str] = [bloque_media, '[DELAY:5]']
    if after:
        partes.append(after)
    return partes


def unir_multimsg(partes: list[str]) -> str:
    return "[MULTI_MSG]" + "[SEP]".join(p for p in partes if p)


def _ids_secciones_activas_ordenadas(modulo: Modulo) -> list[int]:
    from core.models import SeccionModulo

    return list(
        SeccionModulo.objects.filter(modulo=modulo, activa=True)
        .order_by('orden', 'id')
        .values_list('id', flat=True)
    )


def _batch_pasos_desde_indice(modulo: Modulo, qs: list, idx: int) -> list:
    """
    idx en 1..len(qs). Por defecto **una sección por cada *listo*** (confirma comprensión entre bloques).

    El campo ``secciones_por_listo`` en admin puede ser >1 por compatibilidad, pero en WhatsApp
    solo tiene sentido pedir *listo* entre secciones; si está en 2..5 se registra en log y se usa 1.

    Dentro de la misma sección se envían todos los pasos consecutivos hasta una evaluación (incluida)
    o hasta el último paso de esa sección. Corta después del primer paso de evaluación incluido.
    Si la evaluación es el **primer** paso de la sección siguiente, se incluye en el mismo lote
    (mismo disparador de *listo*) para que el enunciado y las opciones no se separen.
    """
    if idx < 1 or idx > len(qs):
        return []
    k_raw = getattr(modulo, 'secciones_por_listo', None)
    try:
        k_config = int(k_raw)
    except (TypeError, ValueError):
        k_config = 1
    k_config = max(1, min(k_config, 5))
    k = 1
    if k_config > 1:
        logger.info(
            '📚 [pasos] secciones_por_listo=%s → usando 1 (un *listo* por sección/bloque) | modulo_id=%s',
            k_config,
            modulo.id,
        )
    sec_order = _ids_secciones_activas_ordenadas(modulo)
    start = qs[idx - 1]
    try:
        i0 = sec_order.index(start.seccion_id)
    except ValueError:
        return [start]
    allowed_sec = set(sec_order[i0 : i0 + k])
    # Importante: no cortar al primer paso de otra sección. En admin el `orden` global
    # puede intercalarse (video sec A, video sec B, texto sec A) y el texto de A
    # quedaba sin enviarse nunca.
    batch = []
    for p in qs[idx - 1 :]:
        if p.seccion_id not in allowed_sec:
            continue
        batch.append(p)
        if p.es_evaluacion:
            break
    # Dentro de la sección: textos antes que media-sola (mejor UX: bienvenida → video).
    if batch and not any(p.es_evaluacion for p in batch):
        def _prio_envio(p):
            has_txt = bool((p.contenido or '').strip())
            has_media = bool((p.media_url or '').strip())
            if has_txt and not has_media:
                return (0, p.orden, p.id)
            if has_txt and has_media:
                return (1, p.orden, p.id)
            return (2, p.orden, p.id)

        batch = sorted(batch, key=_prio_envio)
    # Evaluación como primer paso de la siguiente sección: mismo envío que el bloque actual
    # (si no, solo salía el enunciado y el CTA de *listo* sin opciones A–D).
    if batch and not batch[-1].es_evaluacion:
        try:
            pos = max(qs.index(p) for p in batch)
        except ValueError:
            pos = -1
        if 0 <= pos < len(qs) - 1:
            nxt = qs[pos + 1]
            if nxt.es_evaluacion and nxt not in batch:
                batch.append(nxt)
    return batch


def _siguiente_idx_tras_bloque(qs: list, idx: int, batch: list) -> int:
    """Índice 1-based del próximo paso tras cerrar las secciones del batch.

    Con ``orden`` intercalado (A, B, A, B) el lote ya envió *toda* la sección A
    (pasos tempranos y tardíos). Al cerrar B no debemos reabrir A: si no, el
    alumno ve la bienvenida / textos de A otra vez.
    """
    n = len(qs)
    if not batch:
        return min(idx + 1, n + 1)
    secs_cerradas = {p.seccion_id for p in batch if p.seccion_id}
    # Secciones ya recorridas antes de este lote (pasos con índice < idx).
    secs_previas = {p.seccion_id for p in qs[: idx - 1] if p.seccion_id}
    omitir = secs_cerradas | secs_previas
    for i, p in enumerate(qs, 1):
        if p.seccion_id in omitir:
            continue
        if i < idx:
            continue
        return i
    return n + 1


def _pasos_activos_tienen_media(modulo: Modulo) -> bool:
    """True si algún PasoModulo activo ya trae media propia (video/imagen/pdf)."""
    return (
        pasos_activos_qs(modulo)
        .exclude(media_url__isnull=True)
        .exclude(media_url='')
        .exclude(media_wa_apto=False)
        .exists()
    )


def _urls_y_captions_multimedia_modulo(modulo: Modulo) -> list[tuple[str, str | None]]:
    """Lista (url, caption_opcional) de ArchivoModulo / video del módulo.

    Si los pasos activos ya tienen media, no se reinyecta la pestaña Multimedia
    ni el video legacy: evita el doble envío (archivo viejo + paso nuevo).
    """
    from core.conversacion.response_templates import obtener_video_url

    if _pasos_activos_tienen_media(modulo):
        return []

    items: list[tuple[str, str | None]] = []
    try:
        archivos = list(modulo.archivos_multimedia.filter(activo=True))
    except Exception:
        archivos = []
    urls_vistas: set[str] = set()
    for archivo in archivos:
        try:
            url = (archivo.get_url_para_envio() or '').strip()
        except Exception:
            url = ''
        if not url or url in urls_vistas:
            continue
        urls_vistas.add(url)
        # Sin caption: el título del archivo es nombre de archivo tan a menudo
        # («001.mp4») que no vale la pena arriesgarlo encima del adjunto.
        items.append((url, None))
    if not items:
        try:
            video_url = (obtener_video_url(modulo) or '').strip()
        except Exception:
            video_url = ''
        if video_url and video_url not in urls_vistas:
            items.append((video_url, None))
    return items


def partes_multimedia_modulo(modulo: Modulo) -> list[str]:
    """
    Adjuntos de la pestaña Multimedia / video del módulo (ArchivoModulo).
    En modo pasos estos archivos se ignoraban antes; se reinyectan al abrir el módulo.
    """
    partes: list[str] = []
    for url, cap in _urls_y_captions_multimedia_modulo(modulo):
        partes.append(parte_mensaje_con_media(url, cap))
    if partes:
        partes.append('[DELAY:5]')
        logger.info(
            '📎 [pasos] multimedia de módulo reinyectada | modulo_id=%s n=%s',
            getattr(modulo, 'id', None),
            len(partes) - 1,
        )
    return partes


def _fusionar_multimedia_con_primer_paso(
    multi_items: list[tuple[str, str | None]],
    batch: list,
    curso,
) -> tuple[list[str], list]:
    """
    Evita: burbuja genérica «Aquí tiene el material…» + misma idea del micro aparte.
    Si el primer paso de contenido no trae media propia, su texto va como caption
    del primer ArchivoModulo; el resto de archivos sigue con su caption.
    """
    from core.models import PasoModulo

    if not multi_items or not batch:
        partes = [parte_mensaje_con_media(u, c) for u, c in multi_items]
        if partes:
            partes.append('[DELAY:5]')
        return partes, batch

    first = batch[0]
    body = (first.contenido or '').strip()
    tiene_media_propia = bool((first.media_url or '').strip())
    es_contenido = first.tipo == PasoModulo.TIPO_CONTENIDO and not paso_contenido_con_mc_como_eval(first)

    if not (es_contenido and body and not tiene_media_propia):
        partes = [parte_mensaje_con_media(u, c) for u, c in multi_items]
        if partes:
            partes.append('[DELAY:5]')
        return partes, batch

    url0, _cap0 = multi_items[0]
    # Caption = texto del micro (WhatsApp limita; se corta con margen)
    caption = body if len(body) <= 900 else (body[:897].rstrip() + '…')
    partes: list[str] = [parte_mensaje_con_media(url0, caption)]
    for url, cap in multi_items[1:]:
        partes.append(parte_mensaje_con_media(url, cap))
    partes.append('[DELAY:5]')
    logger.info(
        '📎 [pasos] multimedia fusionada con primer micro | paso_id=%s url=%s',
        getattr(first, 'id', None),
        url0[:80],
    )
    # Primer paso ya va en el caption: no volver a mandar su texto suelto
    return partes, batch[1:]


def _con_frase_de_parte_cerrada(
    texto: str,
    progreso: ProgresoEstudiante,
    modulo: Modulo,
    curso,
    *,
    cerro: bool,
) -> str:
    """La frase va en el mismo mensaje del botón Continuar que cerró la parte."""
    if not cerro or not texto:
        return texto
    from core.curso.drip_schedule import mensaje_bloqueo_avance_siguiente_modulo
    from core.curso.frase_progreso import aplicar_frase_progreso_al_cerrar_modulo

    espera = bool(
        mensaje_bloqueo_avance_siguiente_modulo(
            getattr(progreso, 'estudiante', None), progreso, modulo
        )
    )
    return aplicar_frase_progreso_al_cerrar_modulo(
        texto, modulo, curso, con_espera=espera
    )


def entregar_bloque_secciones_desde_paso(
    progreso: ProgresoEstudiante, modulo: Modulo, idx: int
) -> str:
    """Entrega **una sección (bloque) por cada *listo***; dentro de la sección, todos los pasos hasta evaluación."""
    qs = list(pasos_activos_qs(modulo, progreso=progreso))
    n = len(qs)
    batch_orig = _batch_pasos_desde_indice(modulo, qs, idx)
    if not batch_orig:
        raise ValueError('índice de paso fuera de rango o batch vacío')
    curso = progreso.curso
    partes: list[str] = []
    batch_envio = list(batch_orig)
    # Al abrir el módulo (primer índice), adjuntar Multimedia (fusionada al 1.er micro si aplica).
    if idx == 1:
        multi_items = _urls_y_captions_multimedia_modulo(modulo)
        multi_partes, batch_envio = _fusionar_multimedia_con_primer_paso(
            multi_items, batch_envio, curso
        )
        partes.extend(multi_partes)
    last_sec_id = None
    for paso in batch_envio:
        if paso.seccion_id != last_sec_id:
            if last_sec_id is not None:
                partes.append('[DELAY:2]')
            last_sec_id = paso.seccion_id
        n_opts = len(_opciones_dict(paso))
        logger.info(
            '📚 [pasos] armando micro | paso_id=%s tipo=%s n_opciones=%s tiene_media=%s contenido_len=%s',
            paso.id,
            paso.tipo,
            n_opts,
            bool((paso.media_url or '').strip()),
            len((paso.contenido or '').strip()),
        )
        partes.extend(partes_mensaje_paso(paso, curso, progreso=progreso))
    last_paso = batch_orig[-1]
    next_idx = _siguiente_idx_tras_bloque(qs, idx, batch_orig)
    cerro = False

    if last_paso.es_evaluacion:
        progreso.esperando_respuesta_evaluacion_paso = True
        progreso.paso_evaluacion_paso = last_paso
        # Quedarse en el índice de la evaluación dentro de qs
        progreso.paso_actual_modulo = qs.index(last_paso) + 1
        progreso.save(
            update_fields=[
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
                'paso_actual_modulo',
            ]
        )
        logger.info(
            "📚 [pasos] evaluación paso (bloque) | estudiante_id=%s progreso_id=%s paso_id=%s idx=%s",
            progreso.estudiante_id,
            progreso.id,
            last_paso.id,
            progreso.paso_actual_modulo,
        )
    else:
        progreso.paso_actual_modulo = next_idx
        progreso.esperando_respuesta_evaluacion_paso = False
        progreso.paso_evaluacion_paso = None
        progreso.save(
            update_fields=[
                'paso_actual_modulo',
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
            ]
        )
        cerro = _append_cta_tras_avance_bloque(
            partes, progreso, modulo, qs, n, batch_orig, curso
        )
        logger.info(
            "📚 [pasos] bloque entregado (1 sección por *listo*) | estudiante_id=%s progreso_id=%s "
            "último_paso_id=%s nuevo_idx=%s n_pasos=%s sec_cerrada_ids=%s",
            progreso.estudiante_id,
            progreso.id,
            last_paso.id,
            progreso.paso_actual_modulo,
            n,
            sorted({p.seccion_id for p in batch_orig if p.seccion_id}),
        )

    # Telemetría Centro de Éxito (no debe romper la entrega).
    try:
        from core.models import EstudianteEventoAprendizaje
        from core.analitica.telemetria import registrar_evento

        est = progreso.estudiante
        if idx == 1:
            registrar_evento(
                tipo=EstudianteEventoAprendizaje.TIPO_MODULO_INICIADO,
                estudiante=est,
                curso=curso,
                modulo=modulo,
                metadata={'idx': 1},
            )
        for paso in batch_orig:
            media = (paso.media_url or '').strip()
            registrar_evento(
                tipo=EstudianteEventoAprendizaje.TIPO_CONTENIDO_ENVIADO,
                estudiante=est,
                curso=curso,
                modulo=modulo,
                paso=paso,
                seccion=paso.seccion if paso.seccion_id else None,
                metadata={
                    'paso_tipo': paso.tipo,
                    'paso_orden': paso.orden,
                    'tiene_media': bool(media),
                    'media_url': media[:500] if media else '',
                },
            )
    except Exception as exc:
        logger.warning('telemetria entregar_bloque: %s', exc)

    from core.curso.video_links import reescribir_videos_en_mensaje

    return reescribir_videos_en_mensaje(
        _con_frase_de_parte_cerrada(
            unir_multimsg(partes), progreso, modulo, curso, cerro=cerro
        ),
        estudiante=progreso.estudiante,
        curso=curso,
        modulo=modulo,
    )


def entregar_paso_indice(progreso: ProgresoEstudiante, modulo: Modulo, idx: int) -> str:
    """Entrega el paso en posición idx (1-based) y actualiza progreso."""
    from core.models import PasoModulo

    qs = list(pasos_activos_qs(modulo, progreso=progreso))
    n = len(qs)
    if idx < 1 or idx > n:
        raise ValueError('índice de paso fuera de rango')
    paso = qs[idx - 1]
    curso = progreso.curso
    partes = partes_mensaje_paso(paso, curso, progreso=progreso)
    cerro = False
    if paso.es_evaluacion:
        progreso.paso_actual_modulo = idx
        progreso.esperando_respuesta_evaluacion_paso = True
        progreso.paso_evaluacion_paso = paso
        progreso.save(
            update_fields=[
                'paso_actual_modulo',
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
            ]
        )
        logger.info(
            "📚 [pasos] evaluación paso | estudiante_id=%s progreso_id=%s paso_id=%s idx=%s",
            progreso.estudiante_id,
            progreso.id,
            paso.id,
            idx,
        )
    else:
        progreso.paso_actual_modulo = idx + 1
        progreso.esperando_respuesta_evaluacion_paso = False
        progreso.paso_evaluacion_paso = None
        progreso.save(
            update_fields=[
                'paso_actual_modulo',
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
            ]
        )
        if progreso.paso_actual_modulo <= n:
            partes.append(MSG_LISTO_CONTINUAR_EN_MODULO)
        else:
            cerro = bool(cerrar_modulo_tras_ultimo_paso_si_aplica(progreso, modulo))
            progreso.refresh_from_db()
            from core.conversacion.avance_whatsapp import CTX_FIN_ENTREGA_MODULO, resolver_cta_listo

            partes.append(
                resolver_cta_listo(progreso.estudiante, progreso.curso, CTX_FIN_ENTREGA_MODULO)
            )
        logger.info(
            "📚 [pasos] contenido entregado | estudiante_id=%s progreso_id=%s paso_id=%s nuevo_idx=%s",
            progreso.estudiante_id,
            progreso.id,
            paso.id,
            progreso.paso_actual_modulo,
        )
    from core.curso.video_links import reescribir_videos_en_mensaje

    return reescribir_videos_en_mensaje(
        _con_frase_de_parte_cerrada(
            unir_multimsg(partes), progreso, modulo, curso, cerro=cerro
        ),
        estudiante=progreso.estudiante,
        curso=curso,
        modulo=modulo,
    )


def mensaje_recordatorio_paso_actual(progreso: ProgresoEstudiante, modulo: Modulo) -> Optional[str]:
    """
    Nudge sin reenviar el microcompleto (evita duplicar texto + infografía al *listo*).
    Si hay evaluación pendiente, sí reenvía el enunciado/opciones.
    """
    qs = list(pasos_activos_qs(modulo, progreso=progreso))
    n = len(qs)
    if n == 0:
        return None
    if progreso.esperando_respuesta_evaluacion_paso and progreso.paso_evaluacion_paso_id:
        partes = partes_mensaje_paso(
            progreso.paso_evaluacion_paso, progreso.curso, progreso=progreso,
        )
        partes.append(
            "Cuando puedas, responde según las opciones de arriba 👆 "
            "(letra o mensaje según el tipo de actividad)."
        )
        from core.curso.video_links import reescribir_videos_en_mensaje

        return reescribir_videos_en_mensaje(
            unir_multimsg(partes),
            estudiante=progreso.estudiante,
            curso=progreso.curso,
            modulo=modulo,
        )

    idx = progreso.paso_actual_modulo
    if idx > n:
        return None
    if idx < 1:
        idx = 1
    # No reenviar contenido: el alumno ya lo tiene; solo recordar el CTA.
    return MARCADOR_BOTON_CONTINUEMOS


def _evaluar_abierta_microcontenido_facilitadora(
    estudiante: Estudiante,
    progreso: ProgresoEstudiante,
    paso: PasoModulo,
    respuesta_texto: str,
) -> tuple[object, str, str]:
    """
    Califica evaluación abierta de microcontenido con la misma IA facilitadora
    que la pregunta final del curso. Devuelve (puntaje_o_nota, feedback, sufijo_puntos).
    """
    from core.agentes.tutor_ia_modulo import evaluar_reto_facilitador
    from core.gamificacion.modo import (
        formatear_nota,
        gamificacion_otorga_puntos,
        get_modo_gamificacion,
        modo_usa_calificacion,
        registrar_nota_gamificacion,
        resumen_calificaciones_estudiante,
    )

    modulo = progreso.modulo_actual
    curso = progreso.curso
    modulos_eval = [modulo] if modulo else []
    enunciado = (paso.contenido or '').strip() or 'Pregunta abierta del módulo'
    puntaje = 7
    feedback = (
        '1. Gracias por su respuesta; usted plantea una línea de acción.\n\n'
        '2. Para subir nivel, puede ser más preciso en diagnóstico y acción concreta.\n\n'
        '3. Puntaje total: 7/10'
    )
    puntos_msg = ''

    try:
        modo_gami = get_modo_gamificacion(getattr(estudiante, 'cliente', None))
        puntaje, feedback = evaluar_reto_facilitador(
            modulos_eval,
            respuesta_texto,
            enunciado,
            estudiante_nombre=estudiante.nombre or 'Estudiante',
            curso_nombre=getattr(curso, 'nombre', None),
            modo_gamificacion=modo_gami,
        )
        if modo_usa_calificacion(getattr(estudiante, 'cliente', None)):
            nota_f = float(puntaje)
            registrar_nota_gamificacion(
                estudiante,
                nota_f,
                'reto',
                curso=curso,
                modulo=modulo,
                detalle=f'Evaluación abierta (paso {paso.orden})',
            )
            res_n = resumen_calificaciones_estudiante(
                estudiante,
                curso.id if curso else None,
            )
            prom = res_n.get('promedio')
            extra_prom = (
                f"\n📊 *Promedio acumulado:* {formatear_nota(prom)}/5"
                if prom is not None else ''
            )
            puntos_msg = f"\n\n*Nota:* {formatear_nota(nota_f)}/5{extra_prom}"
        elif gamificacion_otorga_puntos(getattr(estudiante, 'cliente', None), curso):
            from core.gamificacion import PerfilGamificacion

            perfil, _ = PerfilGamificacion.objects.get_or_create(estudiante=estudiante)
            puntaje_10 = int(puntaje)
            puntos = int(max(1, min(10, puntaje_10)) * 5)
            perfil.agregar_puntos(
                puntos,
                f'Evaluación abierta paso {paso.orden}: {puntaje_10}/10',
            )
            perfil.refresh_from_db()
            puntos_msg = f"\n\n💰 *+{puntos} puntos* → Total: *{perfil.puntos_totales} pts*"
    except Exception as exc:
        logger.warning('[pasos] eval abierta facilitadora falló: %s', exc)

    return puntaje, feedback, puntos_msg


def procesar_respuesta_evaluacion_paso(
    estudiante: Estudiante,
    progreso: ProgresoEstudiante,
    texto_crudo: str,
) -> Optional[str]:
    """
    Si está esperando evaluación de paso, evalúa y devuelve MULTI_MSG o str.
    Si no aplica, devuelve None.
    """
    if not progreso.esperando_respuesta_evaluacion_paso or not progreso.paso_evaluacion_paso_id:
        return None
    paso = progreso.paso_evaluacion_paso
    modulo = progreso.modulo_actual
    if not modulo or paso.modulo_id != modulo.id:
        logger.warning(
            "⚠️ [pasos] paso eval fuera de módulo actual | est=%s progreso=%s",
            estudiante.id,
            progreso.id,
        )
        progreso.esperando_respuesta_evaluacion_paso = False
        progreso.paso_evaluacion_paso = None
        progreso.save(
            update_fields=[
                'esperando_respuesta_evaluacion_paso',
                'paso_evaluacion_paso',
            ]
        )
        return None

    from core.models import PasoModulo

    texto = (texto_crudo or '').strip()
    logger.info(
        '📚 [pasos] intento evaluación | est=%s paso_id=%s tipo=%s n_op=%s preview=%r',
        estudiante.id,
        paso.id,
        paso.tipo,
        len(_opciones_dict(paso)),
        (texto_crudo or '')[:160],
    )
    idx = progreso.paso_actual_modulo
    qs = list(pasos_activos_qs(modulo))
    n = len(qs)

    ok = False
    letra_in_eval = ''
    head_facilitadora = None
    if paso.tipo == PasoModulo.TIPO_EVAL_OPC or paso_contenido_con_mc_como_eval(paso):
        letra_in_eval = letra_respuesta_eval(texto)
        if not letra_in_eval:
            logger.info(
                'pasos eval abierta sin letra clara est=%s paso_id=%s',
                estudiante.id,
                paso.id,
            )
            return (
                'Esta pregunta sigue abierta. '
                'Responda con una letra (*A*, *B*, *C* o *D*).'
            )
        letra_ok = _letra_correcta_eval_opciones(paso)
        if not letra_ok:
            logger.error(
                '📚 [pasos] evaluación sin letra correcta (admin) | paso_id=%s',
                paso.id,
            )
            return (
                "⚠️ Esta pregunta no está bien configurada. "
                "Escriba *ayuda* para contactar a soporte."
            )
        ok = bool(letra_in_eval) and letra_in_eval == letra_ok
    elif paso.tipo == PasoModulo.TIPO_EVAL_ABIERTA:
        if texto:
            ok = True
            _puntaje, feedback_ia, puntos_msg = _evaluar_abierta_microcontenido_facilitadora(
                estudiante, progreso, paso, texto,
            )
            head_facilitadora = f"*Facilitadora*\n\n{feedback_ia}{puntos_msg}"
        else:
            ok = False
    elif paso.tipo in (PasoModulo.TIPO_RETO, PasoModulo.TIPO_ENTREGA):
        raw = (texto_crudo or '').strip().lower()
        ok = bool(texto) or raw in ('listo', 'lista', 'ok', 'sí', 'si')
    else:
        ok = bool(texto)

    head = head_facilitadora
    if not ok and letra_in_eval:
        # Un solo intento: la letra equivocada cierra la pregunta y queda como fallo.
        head = _feedback_incorrecto_paso_estilo_mini(paso, letra_in_eval)
    elif not ok:
        fb = (paso.feedback_incorrecto or '').strip() or (
            "❌ Escriba su respuesta para que la facilitadora pueda calificarla."
        )
        logger.info(
            "📚 [pasos] eval incorrecta | est=%s paso_id=%s",
            estudiante.id,
            paso.id,
        )
        return fb

    progreso.esperando_respuesta_evaluacion_paso = False
    progreso.paso_evaluacion_paso = None
    progreso.paso_actual_modulo = idx + 1
    progreso.save(
        update_fields=[
            'esperando_respuesta_evaluacion_paso',
            'paso_evaluacion_paso',
            'paso_actual_modulo',
        ]
    )
    logger.info(
        "📚 [pasos] eval cerrada | est=%s paso_id=%s acierto=%s nuevo_idx=%s n_pasos=%s",
        estudiante.id,
        paso.id,
        ok,
        progreso.paso_actual_modulo,
        n,
    )

    try:
        from core.models import EstudianteEventoAprendizaje
        from core.analitica.telemetria import registrar_evento

        registrar_evento(
            tipo=EstudianteEventoAprendizaje.TIPO_EVALUACION_RESPONDIDA,
            estudiante=estudiante,
            curso=progreso.curso,
            modulo=modulo,
            paso=paso,
            metadata={
                'acierto': ok,
                'paso_tipo': paso.tipo,
                'letra': letra_in_eval or '',
            },
        )
    except Exception as exc:
        logger.warning('telemetria eval cerrada: %s', exc)

    return _respuesta_cola_tras_avanzar_eval_opc(
        estudiante, progreso, paso, n, es_acierto=ok, head_override=head,
    )
