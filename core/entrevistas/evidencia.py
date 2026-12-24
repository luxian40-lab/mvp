"""Si la respuesta trae un hecho, no solo palabras bonitas."""

_HECHOS = (
    'hice',
    'hizo',
    'ayudé',
    'ayude',
    'vendí',
    'vendi',
    'organicé',
    'organice',
    'aprendí',
    'aprendi',
    'resolví',
    'resolvi',
    'cuidé',
    'cuide',
    'sembré',
    'sembre',
    'cobré',
    'cobre',
    'fui',
    'fue',
    'amarré',
    'amarre',
    'logramos',
    'quedó',
    'quedo',
    'anoté',
    'anote',
    'pedí',
    'pedi',
    'enseñó',
    'enseno',
    'yo ',
)


def parece_general(texto: str) -> bool:
    t = ' '.join((texto or '').split())
    if len(t) < 16:
        return True
    palabras = t.split()
    if len(palabras) < 8:
        return True
    if len(palabras) < 12 and not _tiene_hecho(t):
        return True
    return False


def _tiene_hecho(texto: str) -> bool:
    bajo = texto.lower()
    return any(marca in bajo for marca in _HECHOS)


def nota_1_a_5(textos: list) -> int:
    """1 falta información … 5 ejemplo, papel, resultado y aprendizaje."""
    junto = ' '.join(t for t in textos if t)
    if not junto.strip():
        return 1
    if parece_general(junto) and len(junto.split()) < 18:
        return 1
    hecho = _tiene_hecho(junto)
    if not hecho:
        return 2
    bajo = junto.lower()
    resultado = any(
        p in bajo
        for p in (
            'quedó', 'quedo', 'logramos', 'vendimos', 'resultado',
            'al final', 'después', 'despues', 'funcionó', 'funciono',
        )
    )
    aprendio = any(
        p in bajo for p in ('aprendí', 'aprendi', 'aprendimos', 'ahora', 'ya no')
    )
    if hecho and resultado and aprendio:
        return 5
    if hecho and resultado:
        return 4
    if hecho:
        return 3
    return 2
