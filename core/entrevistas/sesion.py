"""Estado de una entrevista. Es un dict. No toca Estudiante ni el curso."""

from core.entrevistas.banco import CONOCER


def sesion_nueva() -> dict:
    return {
        'momento': 'conocer',
        'conocer_i': 0,
        'entrevista_i': 0,
        'sub': 0,
        'ficha': {
            'trabajo': '',
            'experiencia': '',
            'hace_bien': '',
            'vacante': '',
            'sin_experiencia': False,
        },
        'banco': [],
        'items': [],
        'cierre': None,
        'repractica_ids': [],
        'repractica_i': 0,
        'repractica_textos': {},
    }


def abrir() -> tuple:
    """Primer mensaje. Todavía no hay respuesta de la persona."""
    sesion = sesion_nueva()
    texto = (
        'Soy eki Entrevistas. Te ayudo a practicar una entrevista de trabajo.\n\n'
        + CONOCER[0][1]
    )
    return sesion, texto
