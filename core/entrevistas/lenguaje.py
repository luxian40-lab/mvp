"""Palabras que el agente no debe usar con la persona."""

PROHIBIDAS = (
    'coach',
    'feedback',
    'assessment',
    'performance',
    'skills',
    'onboarding',
    'engagement',
    'outcome',
    'benchmark',
    'competenc',
    'soft skill',
    'hard skill',
    'star method',
    'kpi',
)


def tiene_palabra_dificil(texto: str) -> str:
    """Devuelve la palabra prohibida hallada, o vacío."""
    bajo = (texto or '').lower()
    for palabra in PROHIBIDAS:
        if palabra in bajo:
            return palabra
    return ''


def asegurar_sencillo(texto: str) -> str:
    """Si se coló una palabra difícil, la cambia por una sencilla."""
    out = texto or ''
    cambios = (
        ('feedback', 'comentarios para mejorar'),
        ('assessment', 'evaluación'),
        ('performance', 'resultado'),
        ('skills', 'capacidades'),
        ('onboarding', 'primeros pasos'),
        ('engagement', 'participación'),
        ('outcome', 'resultado'),
        ('benchmark', 'comparación'),
        ('competencies', 'capacidades'),
        ('competencia', 'capacidad'),
        ('coach', 'persona que te ayuda'),
    )
    bajo = out.lower()
    for origen, destino in cambios:
        if origen in bajo:
            out = _reemplazar_ci(out, origen, destino)
    return out


def _reemplazar_ci(texto: str, origen: str, destino: str) -> str:
    idx = texto.lower().find(origen)
    if idx < 0:
        return texto
    return texto[:idx] + destino + texto[idx + len(origen):]
