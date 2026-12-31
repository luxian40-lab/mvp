"""Segundo intento para ubicar un municipio escrito a mano.

Solo corre cuando `resolver_ubicacion` no encontró municipio. Cubre
«La Plata Huila», campos invertidos, «Bogotá D.C.», nombres de uso común
y texto de vereda pegado al final. Si hay más de un candidato, no elige.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher, get_close_matches
from functools import lru_cache

BOGOTA = 'BOGOTA, D.C.|BOGOTA, D.C.'

# Nombre de uso común → clave del catálogo.
ALIAS_MUNICIPIO: dict[str, tuple[str, ...]] = {
    'CARTAGENA': ('CARTAGENA DE INDIAS|BOLIVAR',),
    'CUCUTA': ('SAN JOSE DE CUCUTA|NORTE DE SANTANDER',),
    'TUMACO': ('SAN ANDRES DE TUMACO|NARINO',),
    'CODAZZI': ('AGUSTIN CODAZZI|CESAR',),
    'MANAURE': ('MANAURE BALCON DEL CESAR|CESAR',),
    'PIENDAMO': ('PIENDAMO - TUNIA|CAUCA',),
    'MARIQUITA': ('SAN SEBASTIAN DE MARIQUITA|TOLIMA',),
    'RETORNO': ('EL RETORNO|GUAVIARE',),
    'SAN MARTIN DE LOS LLANOS': ('SAN MARTIN|META',),
    'SANTANDER D QUILICHAO': ('SANTANDER DE QUILICHAO|CAUCA',),
    'QUILICHAO': ('SANTANDER DE QUILICHAO|CAUCA',),
    'SANTIAGO DE CALI': ('CALI|VALLE DEL CAUCA',),
    'BUGA': ('GUADALAJARA DE BUGA|VALLE DEL CAUCA',),
    'UBATE': ('VILLA DE SAN DIEGO DE UBATE|CUNDINAMARCA',),
    'TOLU': ('SANTIAGO DE TOLU|SUCRE',),
    'TOLUVIEJO': ('SAN JOSE DE TOLUVIEJO|SUCRE',),
    'SINCE': ('SAN LUIS DE SINCE|SUCRE',),
    'MOMPOX': ('MOMPOS|BOLIVAR',),
    'SANTA CRUZ DE MOMPOX': ('MOMPOS|BOLIVAR',),
}

_BOGOTA = frozenset({
    'BOGOTA', 'BOGOTA DC', 'BOGOTA D C', 'BOGOTA DISTRITO CAPITAL',
    'SANTAFE DE BOGOTA', 'SANTA FE DE BOGOTA', 'DISTRITO CAPITAL',
})
_DEPTO_EXTRA = {
    'GUAJIRA': 'LA GUAJIRA',
    'N SANTANDER': 'NORTE DE SANTANDER',
    'NORTE SANTANDER': 'NORTE DE SANTANDER',
    'N DE SANTANDER': 'NORTE DE SANTANDER',
    'VALLE': 'VALLE DEL CAUCA',
}
_CORTE = re.compile(r'\b(VEREDA|VDA|VERDAD|CORREGIMIENTO|CORR|INSPECCION|BARRIO|FINCA|SECTOR)\b')
_PREFIJO = re.compile(r'^(MUNICIPIO|MPIO|MUN|CIUDAD)( DE)? ')
_UNION = re.compile(r'( (EN|DEL|DE|EL))*( (DEPARTAMENTO|DEPTO|DPTO|DPT|DEP))?( (DE|DEL|EL))*$')


def _compacto(texto: str) -> str:
    return texto.replace(' ', '')


@lru_cache(maxsize=1)
def _indice():
    from portal.geo_catalogo import _indice_catalogo, normalizar_clave_geo

    por_clave, por_depto, deptos = _indice_catalogo()
    nombres: dict[str, set[str]] = {}
    for clave in por_clave:
        nombres.setdefault(normalizar_clave_geo(clave.split('|', 1)[0]), set()).add(clave)
    for alias, claves in ALIAS_MUNICIPIO.items():
        for clave in claves:
            if clave in por_clave:
                nombres.setdefault(alias, set()).add(clave)
    compactos: dict[str, set[str]] = {}
    for nombre, claves in nombres.items():
        compactos.setdefault(_compacto(nombre), set()).update(claves)
    deptos_n = {normalizar_clave_geo(d): d for d in deptos if d != 'BOGOTA, D.C.'}
    deptos_n.update({a: d for a, d in _DEPTO_EXTRA.items() if d in por_depto})
    return nombres, compactos, deptos_n


def _limpiar(texto: str) -> str:
    from portal.geo_catalogo import normalizar_clave_geo

    t = normalizar_clave_geo(texto or '')
    t = _CORTE.split(t, maxsplit=1)[0].strip()
    t = re.sub(r'( COLOMBIA)+$', '', t).strip()
    return _PREFIJO.sub('', t).strip()


def _depto(texto: str) -> str:
    return _indice()[2].get(texto, '')


def _de_depto(claves, depto: str) -> set[str]:
    return {c for c in claves if not depto or c.split('|', 1)[1] == depto}


def _una(claves: set[str]) -> str:
    return next(iter(claves)) if len(claves) == 1 else ''


def _exacto(nombre: str, depto: str = '') -> str:
    nombres, compactos, _ = _indice()
    if not nombre:
        return ''
    if nombre in _BOGOTA and depto in ('', 'CUNDINAMARCA'):
        return BOGOTA
    claves = _de_depto(nombres.get(nombre, ()), depto)
    if not claves:
        claves = _de_depto(compactos.get(_compacto(nombre), ()), depto)
    if not claves and depto:
        for art in ('EL ', 'LA '):
            claves |= _de_depto(nombres.get(art + nombre, ()), depto)
    return _una(claves)


def _parecido(nombre: str, depto: str = '') -> str:
    """Errata pequeña. Sin departamento exige nombre largo y un ganador claro."""
    nombres, _, _ = _indice()
    objetivo = _compacto(nombre)
    if len(objetivo) < (5 if depto else 9):
        return ''
    minimo = 0.82 if depto else 0.88
    puntajes: dict[str, float] = {}
    for cand, claves in nombres.items():
        dentro = _de_depto(claves, depto)
        if not dentro:
            continue
        r = SequenceMatcher(None, objetivo, _compacto(cand)).ratio()
        if r >= minimo - 0.06:
            for c in dentro:
                puntajes[c] = max(r, puntajes.get(c, 0.0))
    orden = sorted(puntajes.items(), key=lambda kv: -kv[1])
    if not orden or orden[0][1] < minimo:
        return ''
    if len(orden) > 1 and orden[0][1] - orden[1][1] < 0.06:
        return ''
    return orden[0][0]


def _partir(texto: str) -> list[tuple[str, str]]:
    """(municipio, departamento) posibles en «municipio departamento» o al revés."""
    deptos = _indice()[2]
    salida = []
    for nombre_d in sorted(deptos, key=len, reverse=True):
        d = deptos[nombre_d]
        if texto.endswith(' ' + nombre_d):
            salida.append((_UNION.sub('', texto[: -len(nombre_d)].strip()), d))
        elif texto.startswith(nombre_d + ' '):
            salida.append((_limpiar(texto[len(nombre_d):].strip()), d))
        elif ' ' not in texto and texto.endswith(nombre_d) and len(texto) > len(nombre_d) + 3:
            salida.append((texto[: -len(nombre_d)], d))
    return [(m, d) for m, d in salida if m]


def _inicio(texto: str, depto: str = '') -> str:
    """Municipio al comienzo y un lugar menor después."""
    partes = texto.split()
    for n in range(len(partes) - 1, 0, -1):
        cand = ' '.join(partes[:n])
        if not depto and (n < 2 or len(cand) < 10):
            break
        if _depto(cand):
            continue
        clave = _exacto(cand, depto)
        if clave:
            return clave
    return ''


def _en_depto(nombre: str, depto: str) -> str:
    return _exacto(nombre, depto) or _parecido(nombre, depto) or _inicio(nombre, depto)


@lru_cache(maxsize=2048)
def buscar_clave(municipio: str, departamento: str) -> str:
    """Clave «MUNICIPIO|DEPARTAMENTO» del catálogo o ''."""
    m, d = _limpiar(municipio), _limpiar(departamento)
    if not m:
        return ''
    if m in _BOGOTA:
        return BOGOTA
    depto = _depto(d)

    # Departamento escrito dentro del campo municipio.
    pares = _partir(m)
    for nombre, dep in pares:
        clave = _exacto(nombre, dep)
        if clave:
            return clave

    # Campos invertidos.
    invertido = _depto(m)
    if invertido and d and not depto:
        return _en_depto(d, invertido)

    if depto:
        return _en_depto(m, depto)

    if not invertido:
        clave = _exacto(m)
        if clave:
            return clave
    for nombre, dep in pares:
        if m.startswith(nombre + ' DE'):
            continue
        clave = _parecido(nombre, dep)
        if clave:
            return clave
    if d and not depto:
        dep = _depto_parecido(d)
        if dep:
            return _en_depto(m, dep)
    if invertido or m in _indice()[0]:
        return ''
    return _parecido(m) or _inicio(m)


def _depto_parecido(texto: str) -> str:
    deptos = _indice()[2]
    hallado = get_close_matches(texto, list(deptos), n=1, cutoff=0.85)
    return deptos[hallado[0]] if hallado else ''
