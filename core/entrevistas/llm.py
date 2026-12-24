"""Modelo opcional. Si no hay clave, el motor usa reglas."""

import json
import logging
import os

logger = logging.getLogger(__name__)

_SISTEMA = (
    'Eres eki Entrevistas. Hablas en español sencillo. '
    'No uses palabras en inglés ni coach, feedback, skills, assessment. '
    'No evalúes por hablar bonito: mira si hay un hecho (qué hizo, cómo, qué pasó). '
    'Responde solo JSON.'
)


def cliente_openai():
    key = (os.environ.get('OPENAI_API_KEY') or '').strip()
    if not key:
        return None
    from openai import OpenAI

    return OpenAI(api_key=key)


def juzgar_con_modelo(pregunta: str, respuesta: str, ficha: dict, client) -> dict:
    """{'general': bool}. Si falla, el caller usa la regla local."""
    cuerpo = (
        'Pregunta: %s\nRespuesta: %s\nTrabajo que busca: %s\n'
        '¿La respuesta es muy general (sin ejemplo de lo que hizo la persona)? '
        'JSON: {"general": true o false}'
    ) % (pregunta, respuesta, (ficha or {}).get('trabajo') or '')
    crudo = _completar(client, cuerpo)
    if not crudo:
        raise ValueError('sin modelo')
    dato = json.loads(crudo)
    if not isinstance(dato, dict):
        raise ValueError('json')
    return {'general': bool(dato.get('general'))}


def _completar(client, user: str) -> str:
    modelo = (os.environ.get('EKI_ENTREVISTAS_MODELO') or 'gpt-4o-mini').strip()
    resp = client.chat.completions.create(
        model=modelo,
        messages=[
            {'role': 'system', 'content': _SISTEMA},
            {'role': 'user', 'content': user},
        ],
        temperature=0,
        max_tokens=80,
    )
    return ((resp.choices or [None])[0].message.content or '').strip()
