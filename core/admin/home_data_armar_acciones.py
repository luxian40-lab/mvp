"""Filas «Requiere acción hoy» del inicio (bloque de _armar)."""
from __future__ import annotations


def armar_acciones_inicio(
    *,
    puede_cert: bool,
    certs: int,
    puede_est: bool,
    sin_progreso: int,
    puede_wh: bool,
    sin_respuesta: int,
    puede_plantilla: bool,
    plantillas: int,
    puede_modulo: bool,
    borradores: int,
) -> list[dict]:
    acciones = []
    if puede_cert and certs:
        acciones.append({
            'clave': 'certs',
            'tono': 'ambar',
            'titulo': 'Certificados por enviar por WhatsApp',
            'conteo': certs,
            'contexto': 'Emitidos y todavía no salen por WhatsApp.',
            'url': '/admin/envio-certificados/',
        })
    if puede_est and sin_progreso:
        acciones.append({
            'clave': 'sin_progreso',
            'tono': 'ambar',
            'titulo': 'Sin progreso',
            'conteo': sin_progreso,
            'contexto': 'Personas activas sin ningún curso empezado.',
            'url': '/admin/core/estudiante/?eki_progreso=sin',
        })
    if puede_wh and sin_respuesta:
        acciones.append({
            'clave': 'sin_respuesta',
            'tono': 'ambar',
            'titulo': 'Mensajes recibidos sin respuesta',
            'conteo': sin_respuesta,
            'contexto': 'Llegaron hace más de 5 minutos y siguen en recibido.',
            'url': '/admin/core/metawebhookevento/?resultado__exact=recibido',
        })
    if puede_plantilla and plantillas:
        acciones.append({
            'clave': 'plantillas',
            'tono': 'azul',
            'titulo': 'Plantillas pendientes en Meta',
            'conteo': plantillas,
            'contexto': 'Estado Pendiente. Meta aún no las aprueba.',
            'url': '/admin/core/plantillameta/?estado__exact=PENDING',
        })
    if puede_modulo and borradores:
        acciones.append({
            'clave': 'borradores',
            'tono': 'gris',
            'titulo': 'Módulos en borrador',
            'conteo': borradores,
            'contexto': 'Cursos activos. El campo no los recibe hasta publicarlos.',
            'url': '/admin/core/modulo/?publicado_wa__exact=0',
        })
    return acciones