"""Armado del cierre: 3+3, mejor, débil, tabla, nota sobre 100."""

from core.entrevistas.banco import AREAS, NOMBRE_AREA
from core.entrevistas.lenguaje import asegurar_sencillo


def snippet(texto: str, n: int = 140) -> str:
    t = ' '.join((texto or '').split())
    if len(t) <= n:
        return t
    return t[: n - 1] + '…'


def dos_mas_debiles(items: list) -> list:
    vivos = [it for it in items if it.get('id')]
    vivos.sort(key=lambda it: (it.get('nota') or 0, it.get('i') or 0))
    return vivos[:2]


def armar_cierre(sesion: dict) -> str:
    items = list(sesion.get('items') or [])
    if not items:
        return (
            'Terminamos. Me faltó material para contarte qué hiciste bien. '
            '¿Quieres intentarlo otra vez?'
        )
    por_nota = sorted(items, key=lambda it: it.get('nota') or 0, reverse=True)
    fuertes = [it for it in por_nota if (it.get('nota') or 0) >= 3][:3]
    if len(fuertes) < 1:
        fuertes = por_nota[:1]
    debiles = [it for it in sorted(items, key=lambda it: it.get('nota') or 0) if (it.get('nota') or 0) <= 3][:3]
    if not debiles:
        debiles = list(reversed(por_nota))[:1]
    mejor = por_nota[0]
    peor = sorted(items, key=lambda it: it.get('nota') or 0)[0]
    lineas = [
        'Terminamos la entrevista. Ahora te voy a contar qué hiciste bien y qué puedes mejorar.',
        '',
        '*Lo que hiciste bien*',
    ]
    for i, it in enumerate(fuertes[:3], 1):
        lineas.append(f'{i}. {_punto_fuerte(it)}')
    lineas.extend(['', '*Lo que puedes mejorar*'])
    for i, it in enumerate(debiles[:3], 1):
        lineas.append(f'{i}. {_punto_mejora(it)}')
    lineas.extend([
        '',
        '*Tu mejor respuesta*',
        _punto_fuerte(mejor),
        '',
        '*Respuesta que debes mejorar*',
        _reconstruir(peor),
        '',
        '*Resultado por áreas*',
    ])
    medias = _medias(items)
    for area in AREAS:
        lineas.append(f'{NOMBRE_AREA[area]} | {medias[area]}/5')
    general = int(round(sum(it.get('nota') or 0 for it in items) / max(len(items), 1) * 20))
    lineas.extend([
        '',
        '*Resultado general*',
        f'{general} de 100. Esta nota sirve para ayudarte a prepararte mejor. '
        'No define tu valor como persona ni significa que una empresa te contrataría o no.',
        '',
        '¿Quieres volver a practicar las dos preguntas en las que puedes mejorar más?',
    ])
    return asegurar_sencillo('\n'.join(lineas))


def comparar_repractica(antes: dict, texto_nuevo: str, nota_nueva: int) -> str:
    vieja = antes.get('nota') or 0
    if nota_nueva > vieja:
        motivo = (
            'Esta respuesta fue mejor porque ahora explicaste con más claridad '
            'qué hiciste y qué resultado obtuviste.'
        )
    elif nota_nueva == vieja:
        motivo = (
            'Esta respuesta quedó parecida. Sigue faltando un ejemplo de lo que hiciste tú '
            'y de qué pasó al final.'
        )
    else:
        motivo = (
            'Esta vez se entendió menos. Vuelve al ejemplo: qué hiciste tú y qué pasó después.'
        )
    return asegurar_sencillo(
        motivo + '\n\nDe lo que contaste ahora: ' + snippet(texto_nuevo, 160)
    )


def _mejor_texto(it: dict) -> str:
    respuestas = [t for t in (it.get('respuestas') or []) if (t or '').strip()]
    if not respuestas:
        return ''
    return max(respuestas, key=lambda t: len(t.split()))


def _punto_fuerte(it: dict) -> str:
    hecho = snippet(_mejor_texto(it))
    if hecho:
        return f'En «{it.get("pregunta", "")}» contaste un hecho: {hecho}'
    return f'Completaste la pregunta: {it.get("pregunta", "")}'


def _punto_mejora(it: dict) -> str:
    return (
        f'En «{it.get("pregunta", "")}» falta un ejemplo de lo que hiciste tú '
        'y de qué pasó al final. Cuenta el caso en tres partes: qué pasaba, qué hiciste, qué quedó.'
    )


def _reconstruir(it: dict) -> str:
    hecho = snippet(_mejor_texto(it), 180)
    base = 'Usa solo lo que ya contaste. No inventes.'
    if hecho:
        return f'{it.get("pregunta", "")}\nTú dijiste: {hecho}\n{base} Completa qué hiciste tú y qué pasó después.'
    return f'{it.get("pregunta", "")}\n{base}'


def _medias(items: list) -> dict:
    cubetas = {a: [] for a in AREAS}
    for it in items:
        area = it.get('area') or 'hablar'
        if area not in cubetas:
            area = 'hablar'
        cubetas[area].append(it.get('nota') or 0)
    out = {}
    for area in AREAS:
        vals = cubetas[area]
        out[area] = int(round(sum(vals) / len(vals))) if vals else 1
    return out
