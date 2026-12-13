"""Frase de progreso al cerrar un módulo (Corte G / P-progreso)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from core.conversacion.multimsg import MULTI_MSG, SEP, partir_sep

if TYPE_CHECKING:
    from core.models import Curso, Modulo

_FALTAN_PALABRAS = {
    1: 'Falta una',
    2: 'Faltan dos',
    3: 'Faltan tres',
    4: 'Faltan cuatro',
    5: 'Faltan cinco',
}


def _parte_entera(modulo: Modulo | None) -> int:
    if modulo is None:
        return 0
    try:
        return int(modulo.numero)
    except (TypeError, ValueError, AttributeError):
        return 0


def frase_al_cerrar_modulo(
    modulo: Modulo | None,
    total: int,
    *,
    con_espera: bool = False,
) -> str:
    parte = _parte_entera(modulo)
    try:
        total_i = int(total)
    except (TypeError, ValueError):
        total_i = 0
    if parte <= 0 or total_i <= 0 or parte > total_i:
        return ''
    if parte >= total_i:
        return ''
    faltan = total_i - parte
    if faltan in _FALTAN_PALABRAS:
        faltan_txt = _FALTAN_PALABRAS[faltan]
    else:
        faltan_txt = f'Faltan {faltan}'
    base = f'Parte {parte} de {total_i}. {faltan_txt} y sale el diploma.'
    if not con_espera:
        base += ' Puede seguir ahora.'
    return base


def pegar_frase_progreso(texto: str, frase: str) -> str:
    if not frase or not texto:
        return texto
    if texto.startswith(frase):
        return texto
    if texto.startswith(frase + '\n\n'):
        return texto
    if texto.startswith(MULTI_MSG):
        cuerpo = texto[len(MULTI_MSG):]
        partes = partir_sep(cuerpo)
        if not partes:
            return frase + '\n\n' + texto
        primera = partes[0]
        if primera.startswith(frase):
            return texto
        partes[0] = frase + '\n\n' + primera
        return MULTI_MSG + SEP.join(partes)
    return frase + '\n\n' + texto


def aplicar_frase_progreso_al_cerrar_modulo(
    texto: str,
    modulo: Modulo | None,
    curso: Curso | None,
    *,
    con_espera: bool = False,
) -> str:
    from django.conf import settings

    if not getattr(settings, 'EKI_FRASE_PROGRESO_TURNO', False):
        return texto
    if not texto:
        return texto
    from core.curso.modulo_publicacion import total_modulos_publicados_wa

    total = total_modulos_publicados_wa(curso)
    frase = frase_al_cerrar_modulo(modulo, total, con_espera=con_espera)
    return pegar_frase_progreso(texto, frase)