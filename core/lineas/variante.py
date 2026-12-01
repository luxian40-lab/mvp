"""Dos variantes de línea. No es otro servicio: el menú pregunta aquí.

La principal es la versión Meta: carrusel, varios cursos y agentes.
La segunda es el modo Twilio: curso lineal, solo Formador y Compañero,
sin carrusel y sin lista de agentes. El aula sigue en Twilio HTTP.
"""
from core.lineas.meta import USO_SOLO_CURSOS, lineas_producto
from core.lineas.perfil import PERFIL_COMPLETA, PerfilLinea

# Alias de producto: mismo flag técnico, nombre claro.
USO_MODO_TWILIO = USO_SOLO_CURSOS

TEXTO_LINEA_MODO_TWILIO = (
    "Esta línea es solo del curso.\n\n"
    "Si ya está inscrito, escriba *continuar* para seguir. "
    "El Formador y el Compañero lo acompañan dentro del módulo.\n\n"
    "Aquí no hay menú de varios cursos ni asesores aparte."
)

# Compatibilidad con imports anteriores.
TEXTO_LINEA_SOLO_CURSOS = TEXTO_LINEA_MODO_TWILIO


def es_solo_cursos(phone_id: str | None = None) -> bool:
    """True = línea 2 / modo Twilio (curso lineal)."""
    if phone_id is None:
        import importlib

        phone_id = importlib.import_module('core.canal.sandbox_canal').phone_id_de_salida()
    buscado = str(phone_id or '').strip()
    if not buscado:
        return False
    for linea in lineas_producto():
        if linea.phone_id == buscado:
            return linea.uso == USO_SOLO_CURSOS
    return False


def perfil_de(phone_id: str | None = None) -> PerfilLinea:
    """Perfil de la línea de ese phone id; sin phone id, el de salida del turno.

    Línea que no está en el registro = perfil principal, como `es_solo_cursos`.
    """
    if phone_id is None:
        import importlib

        phone_id = importlib.import_module('core.canal.sandbox_canal').phone_id_de_salida()
    buscado = str(phone_id or '').strip()
    if buscado:
        for linea in lineas_producto():
            if linea.phone_id == buscado:
                return linea.perfil
    return PERFIL_COMPLETA


def es_modo_twilio(phone_id: str | None = None) -> bool:
    """Alias de ``es_solo_cursos`` (línea de curso lineal).

    No significa «el proveedor es Twilio». Código nuevo: use el perfil
    (``curso_directo`` / ``es_solo_cursos``), no este nombre (R5).
    """
    return es_solo_cursos(phone_id)


def e164_linea_principal() -> str:
    """E.164 de la primera línea completa (menú Formación/Asesoría). Vacío si no hay."""
    from core.lineas.perfil import USO_COMPLETA

    for linea in lineas_producto():
        if linea.uso == USO_COMPLETA and (linea.e164 or '').strip():
            return str(linea.e164).strip()
    return ''
