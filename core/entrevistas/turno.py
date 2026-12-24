"""Un turno: un texto de la persona → un mensaje del agente."""

from core.entrevistas.banco import (
    CONOCER,
    INTRO,
    PROFUNDIZAR,
    banco_entrevista,
    es_sin_experiencia,
)
from core.entrevistas.cierre import armar_cierre, comparar_repractica, dos_mas_debiles
from core.entrevistas.evidencia import nota_1_a_5, parece_general
from core.entrevistas.lenguaje import asegurar_sencillo

_SALIR = frozenset({'salir', 'terminar', 'cancelar'})
_SI = frozenset({'sí', 'si', 'yes', 'ok', 'dale', 'vamos', 'claro'})
_NO = frozenset({'no', 'nop', 'luego', 'después', 'despues'})


def turno(sesion: dict, texto: str, *, juzgar=None) -> tuple:
    s = dict(sesion)
    s['ficha'] = dict(s.get('ficha') or {})
    s['items'] = list(s.get('items') or [])
    bruto = (texto or '').strip()
    if bruto.lower() in _SALIR:
        s['momento'] = 'fin'
        return s, 'Listo. Cuando quieras practicar otra vez, aquí estoy.'
    momento = s.get('momento') or 'conocer'
    if momento == 'conocer':
        return _conocer(s, bruto)
    if momento == 'entrevista':
        return _entrevista(s, bruto, juzgar=juzgar)
    if momento == 'esperar_repractica':
        return _decidir_repractica(s, bruto)
    if momento == 'repractica':
        return _repractica(s, bruto, juzgar=juzgar)
    s['momento'] = 'fin'
    return s, 'Cuando quieras, escribe de nuevo. Suerte en tu entrevista.'


def _poca_sustancia(bruto: str) -> bool:
    letras = ''.join(c for c in (bruto or '') if c.isalpha())
    return len(letras) < 2


def _conocer(s: dict, bruto: str) -> tuple:
    i = int(s.get('conocer_i') or 0)
    if i > 0 or (bruto and i == 0):
        if _poca_sustancia(bruto):
            return s, 'Cuéntame un poco más, en tus palabras.'
        _guardar_conocer(s, i, bruto)
        i += 1
        s['conocer_i'] = i
    if i >= len(CONOCER):
        return _tras_intro(s)
    return s, CONOCER[i][1]


def _guardar_conocer(s: dict, i: int, bruto: str) -> None:
    clave = CONOCER[i][0]
    ficha = s['ficha']
    if clave == 'k_trabajo':
        ficha['trabajo'] = bruto
    elif clave == 'k_experiencia':
        ficha['experiencia'] = bruto
        ficha['sin_experiencia'] = es_sin_experiencia(bruto)
    elif clave == 'k_bien':
        ficha['hace_bien'] = bruto
    elif clave == 'k_vacante':
        ficha['vacante'] = '' if bruto.lower() in _NO else bruto


def _tras_intro(s: dict) -> tuple:
    s['banco'] = banco_entrevista(s.get('ficha') or {})
    s['entrevista_i'] = 0
    s['sub'] = 0
    s['momento'] = 'entrevista'
    return s, asegurar_sencillo(INTRO + '\n\n' + _pregunta_actual(s))


def _entrevista(s: dict, bruto: str, *, juzgar) -> tuple:
    if not bruto:
        return s, 'Cuéntame un poco más, en tus palabras.'
    banco = s.get('banco') or banco_entrevista(s.get('ficha') or {})
    s['banco'] = banco
    i = int(s.get('entrevista_i') or 0)
    if i >= len(banco):
        return _pasar_a_cierre(s)
    item = _item_abierto(s, banco[i], i)
    item['respuestas'].append(bruto)
    general = _es_general(bruto, juzgar, banco[i][1], s)
    sub = int(s.get('sub') or 0)
    if general and sub < 2:
        s['sub'] = sub + 1
        return s, PROFUNDIZAR[min(sub, len(PROFUNDIZAR) - 1)]
    _cerrar_item(item)
    s['sub'] = 0
    s['entrevista_i'] = i + 1
    if s['entrevista_i'] >= len(banco):
        return _pasar_a_cierre(s)
    return s, _con_progreso(s, _pregunta_actual(s))


def _item_abierto(s: dict, spec: tuple, i: int) -> dict:
    qid, pregunta, area = spec
    if s['items'] and s['items'][-1].get('id') == qid and s['items'][-1].get('abierto'):
        return s['items'][-1]
    item = {
        'id': qid,
        'i': i,
        'pregunta': pregunta,
        'area': area,
        'respuestas': [],
        'nota': 0,
        'abierto': True,
    }
    s['items'].append(item)
    return item


def _cerrar_item(item: dict) -> None:
    item['nota'] = nota_1_a_5(item.get('respuestas') or [])
    item['abierto'] = False


def _es_general(bruto: str, juzgar, pregunta: str, s: dict) -> bool:
    if juzgar is None:
        return parece_general(bruto)
    try:
        dato = juzgar(pregunta, bruto, s.get('ficha') or {})
    except (TypeError, ValueError, KeyError):
        return parece_general(bruto)
    if isinstance(dato, dict) and 'general' in dato:
        return bool(dato['general'])
    return parece_general(bruto)


def _pregunta_actual(s: dict) -> str:
    banco = s.get('banco') or []
    i = int(s.get('entrevista_i') or 0)
    if i >= len(banco):
        return ''
    return banco[i][1]


def _con_progreso(s: dict, pregunta: str) -> str:
    i = int(s.get('entrevista_i') or 0)
    n = len(s.get('banco') or [])
    if i in (5, 10) and n:
        return f'Vamos muy bien. Llevamos {i} de {n} preguntas.\n\n{pregunta}'
    return pregunta


def _pasar_a_cierre(s: dict) -> tuple:
    texto = armar_cierre(s)
    s['cierre'] = texto
    s['repractica_ids'] = [it['id'] for it in dos_mas_debiles(s.get('items') or [])]
    s['momento'] = 'esperar_repractica'
    return s, texto


def _decidir_repractica(s: dict, bruto: str) -> tuple:
    t = bruto.lower()
    if t in _NO or t.startswith('no'):
        s['momento'] = 'fin'
        return s, 'Cuando quieras, escribe de nuevo. Suerte en tu entrevista.'
    if t in _SI or t.startswith('sí') or t.startswith('si '):
        s['momento'] = 'repractica'
        s['repractica_i'] = 0
        return s, _pregunta_repractica(s)
    return s, 'Escribe sí para practicar otra vez esas dos preguntas, o no para terminar.'


def _pregunta_repractica(s: dict) -> str:
    ids = s.get('repractica_ids') or []
    i = int(s.get('repractica_i') or 0)
    if i >= len(ids):
        return ''
    qid = ids[i]
    for it in s.get('items') or []:
        if it.get('id') == qid:
            return it.get('pregunta') or ''
    return ''


def _repractica(s: dict, bruto: str, *, juzgar) -> tuple:
    if not bruto:
        return s, 'Cuéntame un poco más, en tus palabras.'
    ids = s.get('repractica_ids') or []
    i = int(s.get('repractica_i') or 0)
    if i >= len(ids):
        s['momento'] = 'fin'
        return s, 'Cuando quieras, escribe de nuevo. Suerte en tu entrevista.'
    qid = ids[i]
    antes = next((it for it in s.get('items') or [] if it.get('id') == qid), {})
    nota = nota_1_a_5([bruto])
    if juzgar is not None and _es_general(bruto, juzgar, antes.get('pregunta') or '', s):
        nota = min(nota, 2)
    textos = dict(s.get('repractica_textos') or {})
    textos[qid] = bruto
    s['repractica_textos'] = textos
    mensaje = comparar_repractica(antes, bruto, nota)
    s['repractica_i'] = i + 1
    if s['repractica_i'] < len(ids):
        return s, mensaje + '\n\n' + _pregunta_repractica(s)
    s['momento'] = 'fin'
    return s, mensaje + '\n\nCuando quieras, escribe de nuevo. Suerte en tu entrevista.'
