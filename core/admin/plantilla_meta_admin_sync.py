"""Mensajes de resumen para sync de catálogo Meta en el admin."""


def texto_resumen_sincronizacion(resumen: dict) -> str:
    return (
        f"Nuevas: {resumen.get('nuevas', 0)}. "
        f"Actualizadas: {resumen.get('actualizadas', 0)}. "
        f"Sin cambios: {resumen.get('sin_cambios', 0)}. "
        f"Con error: {resumen.get('con_error', 0)}. "
        f"No existen en Meta: {resumen.get('ausentes', 0)}."
    )