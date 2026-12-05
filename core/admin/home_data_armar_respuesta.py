"""Dict de respuesta del inicio armado (cierre de _armar)."""
from __future__ import annotations


def respuesta_inicio_armada(
    *,
    saludo: str,
    fecha: str,
    ahora,
    twilio_mes: str,
    tooltip_fallos: str,
    activas: int,
    avance: int,
    completaron: int,
    envios_fallidos: int,
    errores_24: int,
    acciones: list[dict],
    lineas: list[dict],
    mensajes: dict,
    errores: list[dict],
    plantillas: int,
    borradores: int,
    puede_plantilla: bool,
    puede_modulo: bool,
) -> dict:
    return {
        'saludo': saludo,
        'fecha_linea': fecha,
        'actualizado': ahora.strftime('%H:%M'),
        'twilio_mes': twilio_mes,
        'cifras': [
            {'clave': 'activas', 'label': 'Personas activas', 'valor': str(activas)},
            {'clave': 'avance', 'label': 'Avance promedio', 'valor': f'{avance}%'},
            {
                'clave': 'completaron',
                'label': 'Completaron este mes',
                'valor': str(completaron),
            },
            {
                'clave': 'fallos',
                'label': 'Fallos en 24 h',
                'valor': str(envios_fallidos + errores_24),
                'tooltip': tooltip_fallos,
            },
        ],
        'acciones': acciones[:6],
        'lineas': lineas,
        'chart_data': mensajes['chart_data'],
        'chart_options': mensajes['chart_options'],
        'mensajes_nota': mensajes['nota'],
        'errores': errores,
        'errores_tabla': {
            'headers': ['Hora', 'Qué pasó', 'Teléfono', 'Línea'],
            'rows': [
                {'cols': [e['hora'], e['que'], e['sufijo'], e['linea']]}
                for e in errores
            ],
        },
        'errores_url': '/admin/core/metawebhookevento/?resultado__exact=error',
        'badges': {
            'plantillas': plantillas if puede_plantilla else 0,
            'modulos': borradores if puede_modulo else 0,
        },
    }