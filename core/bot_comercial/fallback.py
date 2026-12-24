"""Fallback de Nat cuando el RAG no alcanza.

Movido desde core.bot_comercial.webhook sin cambiar el turno.
El webhook reexporta estos nombres para que el caller no cambie.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def _bot_comercial_sin_contexto_natural(pregunta: str, cliente=None) -> str:
    """Respuestas cuando aún no hay contexto RAG suficiente (tono formal agrónomo)."""
    from core.agentes.nati import obtener_nombre_bot

    nombre = obtener_nombre_bot(cliente)
    q = (pregunta or '').strip().lower()

    saludos = {'hola', 'buenas', 'buenos dias', 'buen día', 'buenas tardes', 'buenas noches', 'hey'}
    if q in saludos or any(s in q for s in ['hola', 'buenas', 'buen dia', 'buen día']):
        return (
            f"Buenos días. Soy {nombre}, agrónoma virtual de eki.\n\n"
            "Le acompaño en manejo técnico de su cultivo y, si usted lo solicita, "
            "en orientación de catálogo con base en información oficial.\n\n"
            "Indíqueme, por favor, su cultivo y qué necesita resolver."
        )

    if 'gulupa' in q or 'gulupa' in q:
        return (
            "Perfecto, trabajemos *gulupa*.\n\n"
            "Puedo orientarle en suelo, pH, altitud, nutrición y manejo sanitario "
            "con la información técnica disponible.\n\n"
            "Para una respuesta precisa, indíqueme el punto puntual que desea resolver primero."
        )

    return (
        "Entendido. Vamos a resolverlo de forma técnica y práctica.\n\n"
        "Indíqueme cultivo y objetivo puntual (suelo, nutrición, plaga o enfermedad) "
        "y le responderé con base en la información oficial disponible."
    )


def _extraer_texto_archivo_simple(ruta_archivo: str, *, xlsx_max_rows=None) -> str:
    """Extracción liviana de texto para fallback cuando RAG vectorial no retorna contexto.

    xlsx_max_rows: en Excel limita filas extraídas (evita bloquear Gunicorn con hojas enormes).
    """
    import os

    ext = os.path.splitext(ruta_archivo)[1].lower()
    try:
        if ext == '.txt':
            with open(ruta_archivo, 'r', encoding='utf-8', errors='ignore') as f:
                t = f.read()
                return t[:120000]
        if ext == '.pdf':
            from PyPDF2 import PdfReader

            reader = PdfReader(ruta_archivo)
            parts = []
            for i, p in enumerate(reader.pages):
                if i >= 45:
                    break
                parts.append(p.extract_text() or "")
            return "\n".join(parts)[:120000]
        if ext == '.docx':
            from docx import Document

            doc = Document(ruta_archivo)
            return "\n".join(p.text for p in doc.paragraphs)[:80000]
        if ext in ('.xlsx', '.xlsm'):
            from core.agentes.rag_eki_multitenant import RAGClienteCurso

            mr = xlsx_max_rows if xlsx_max_rows is not None else None
            return (RAGClienteCurso._extraer_xlsx(ruta_archivo, max_rows=mr) or '').strip()[:120000]
    except (OSError, ImportError, ValueError, KeyError, TypeError):
        logger.exception('nat_extraer_texto_archivo_fail ext=%s', ext)
        return ""
    return ""


def _contexto_fallback_desde_documentos(
    cliente_ids: list,
    pregunta: str,
    max_chars: int = 1800,
    *,
    max_docs: int = 8,
    xlsx_max_rows: int | None = 3200,
) -> str:
    """Fallback semántico simple sobre documentos indexados para evitar respuestas vacías."""
    from django.db.models import Q
    from core.models import DocumentoRAGComercial
    import re

    tokens = [t for t in re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]{3,}", (pregunta or '').lower())][:12]

    p_q = (pregunta or '').lower()
    consulta_catalogo = bool(
        re.search(
            r'precio|precios|cotiz|lista|tarifa|valor|cu[aá]nto|cuesta|insumo|producto|'
            r'cat[aá]logo|bulto|arroba|\bkg\b|kilo|dosis|paquete|mezcla|fertil|herbic|fungic',
            p_q,
        )
    )

    base_qs = DocumentoRAGComercial.objects.filter(estado='indexado').filter(
        Q(cliente_id__in=cliente_ids) | Q(cliente__isnull=True)
    )
    if consulta_catalogo:
        from django.db.models import Case, IntegerField, When

        qs = base_qs.annotate(
            _catprio=Case(
                When(cliente__isnull=True, then=0),
                default=1,
                output_field=IntegerField(),
            )
        ).order_by('_catprio', '-fecha_indexado', '-fecha_subida')[: max(4, max_docs + 4)]
    else:
        qs = base_qs.order_by('-fecha_indexado', '-fecha_subida')[: max(4, max_docs + 2)]

    fragmentos = []
    chars_total = 0
    docs_procesados = 0
    ya_extracto_general = False
    for doc in qs:
        if docs_procesados >= max_docs:
            break
        ruta_temp = None
        try:
            ruta = doc.archivo.path
        except (OSError, ValueError, AttributeError, NotImplementedError):
            # S3 no tiene ruta local: NotImplementedError. Bajar a temporal.
            ruta_temp = doc._descargar_temp()
            ruta = ruta_temp
        if not ruta:
            continue

        try:
            texto = _extraer_texto_archivo_simple(ruta, xlsx_max_rows=xlsx_max_rows)
        finally:
            if ruta_temp:
                import os

                try:
                    os.unlink(ruta_temp)
                except OSError:
                    logger.exception('nat_fallback_temp_borrar')
        docs_procesados += 1
        if not texto:
            continue

        texto_norm = texto.lower()
        score = sum(1 for tk in tokens if tk in texto_norm)
        usar_extracto_inicial = (
            consulta_catalogo
            and doc.cliente_id is None
            and score <= 0
            and not ya_extracto_general
        )
        if score <= 0 and tokens and not usar_extracto_inicial:
            continue

        pos = 0
        if score > 0:
            for tk in tokens:
                p = texto_norm.find(tk)
                if p >= 0:
                    pos = p
                    break
        if usar_extracto_inicial:
            ini, fin = 0, min(len(texto), 1600)
            ya_extracto_general = True
        else:
            ini = max(0, pos - 260)
            fin = min(len(texto), pos + 640)
        snippet = texto[ini:fin].strip().replace('\x00', ' ')
        if not snippet:
            continue

        bloque = f"[Fuente: {doc.nombre}]\n{snippet}"
        if chars_total + len(bloque) > max_chars:
            break
        fragmentos.append(bloque)
        chars_total += len(bloque)

    if not fragmentos:
        return ""

    return (
        "\n\n📚 CONTEXTO DOCUMENTAL (fallback por archivo indexado):\n"
        + "\n---\n".join(fragmentos)
        + "\n\n⚠️ Usa esta información como base técnica prioritaria."
    )


def _normalizar_consulta_web(pregunta: str) -> str:
    """Normaliza consulta para búsquedas web/académicas de respaldo."""
    import re

    tokens = re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]{3,}", (pregunta or '').lower())
    stop = {
        'para', 'como', 'donde', 'cuando', 'cuanto', 'cuantos', 'cual', 'cuales',
        'tengo', 'necesito', 'quiero', 'sobre', 'desde', 'hasta', 'entre', 'esta',
        'este', 'estos', 'estas', 'porque', 'favor', 'hola', 'buenas', 'dias',
        'tarde', 'noche', 'gracias', 'cultivo', 'agricola', 'agricultura',
    }
    claves = [t for t in tokens if t not in stop]
    if not claves:
        return (pregunta or '').strip()[:120]
    return ' '.join(claves[:10]).strip()


def _bot_comercial_respuesta_sin_llm(
    pregunta: str,
    contexto_rag: str,
    contexto_web: str = '',
    cliente=None,
) -> str:
    """Respuesta degradada: reglas + texto RAG/web, sin llamar al LLM."""
    contexto_base = contexto_rag or contexto_web
    tiene_rag = bool(contexto_rag)
    if not contexto_base:
        return _bot_comercial_sin_contexto_natural(pregunta, cliente=cliente)

    if tiene_rag:
        encabezado = "Con base en la información oficial de eki:"
        cierre = "Si aplica cotización, compárteme cantidad, municipio y cultivo."
    else:
        encabezado = (
            "Aún no tengo información oficial de eki suficiente para resolver eso. "
            "Le comparto un respaldo técnico general:"
        )
        cierre = (
            "Si ya tiene ficha técnica o precios del producto, le pido que los hagamos "
            "llegar al equipo de eki para darle una recomendación exacta por cultivo y necesidad."
        )

    return (
        f"{encabezado}\n\n"
        f"{contexto_base[:1200]}\n\n"
        f"{cierre}"
    )
