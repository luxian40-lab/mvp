"""Preguntas fijas. Una por mensaje. Lenguaje sencillo."""

CONOCER = (
    ('k_trabajo', '¿Qué trabajo estás buscando?'),
    (
        'k_experiencia',
        '¿Has trabajado antes? Puede ser un empleo, un negocio propio o algo informal.',
    ),
    ('k_bien', '¿Qué crees que haces bien?'),
    (
        'k_vacante',
        '¿Tienes la información del trabajo al que quieres aplicar? '
        'Si la tienes, pégala aquí. Si no, escribe no.',
    ),
)

INTRO = (
    'Hola. Vamos a practicar una entrevista de trabajo.\n\n'
    'Te haré una pregunta a la vez.\n\n'
    'No busco respuestas perfectas. Quiero conocer lo que has hecho, '
    'cómo piensas y cómo enfrentas diferentes situaciones.\n\n'
    'Al final te diré qué hiciste bien y qué puedes mejorar.'
)

ANTES_SITUACION = (
    (
        'e_sobre_ti',
        'Cuéntame un poco sobre ti y por qué te interesa este trabajo.',
        'hablar',
    ),
    (
        'e_por_que',
        '¿Qué te llamó la atención de este trabajo?',
        'hablar',
    ),
    (
        'e_orgulloso',
        'Cuéntame algo que hayas hecho y de lo que te sientas orgulloso.',
        'resultados',
    ),
    (
        'e_problema',
        'Cuéntame una situación en la que tuviste un problema y tuviste que buscar una solución.',
        'resolver',
    ),
    (
        'e_otros',
        'Cuéntame una situación en la que tuviste que trabajar con otras personas para lograr algo.',
        'otros',
    ),
    (
        'e_aprender',
        'Cuéntame algo que tuviste que aprender rápido.',
        'aprender',
    ),
    (
        'e_error',
        'Cuéntame un error que hayas cometido. No te voy a juzgar: quiero saber qué hiciste después.',
        'aprender',
    ),
)

E_VIDA = (
    'e_vida',
    'Cuéntame una situación en la que hayas tenido una responsabilidad importante. '
    'Puede ser en el colegio, la familia, la finca, un grupo o un trabajo informal.',
    'hablar',
)

CIERRE_PREGUNTAS = (
    (
        'e_por_que_bien',
        '¿Por qué crees que podrías hacer bien este trabajo?',
        'hablar',
    ),
    (
        'e_preguntar',
        'Si esta fuera una entrevista real, ¿qué te gustaría preguntarle a la empresa?',
        'hablar',
    ),
)

PROFUNDIZAR = (
    'Cuéntame un ejemplo concreto.',
    '¿Qué hiciste tú exactamente?',
    '¿Qué pasó después?',
    '¿Cómo sabes que salió bien?',
)

AREAS = (
    'hablar',
    'resolver',
    'otros',
    'aprender',
    'resultados',
)

NOMBRE_AREA = {
    'hablar': 'Hablar de sí mismo',
    'resolver': 'Resolver problemas',
    'otros': 'Trabajar con otros',
    'aprender': 'Aprender',
    'resultados': 'Mostrar resultados',
}


def situacional(trabajo: str) -> tuple:
    t = (trabajo or '').lower()
    if any(p in t for p in ('venta', 'vendedor', 'tienda', 'comercio')):
        pregunta = 'Un cliente te dice que el producto es muy caro. ¿Qué harías?'
    elif any(p in t for p in ('atención', 'atencion', 'cliente', 'servicio')):
        pregunta = 'Un cliente llega molesto. ¿Cómo lo atenderías?'
    elif any(p in t for p in ('líder', 'lider', 'jefe', 'equipo', 'coordin')):
        pregunta = 'Tu equipo no está cumpliendo la meta. ¿Qué harías?'
    else:
        pregunta = 'Te das cuenta de que algo se está haciendo mal en el trabajo. ¿Qué harías?'
    return ('e_situacion', pregunta, 'resolver')


def banco_entrevista(ficha: dict) -> list:
    lista = list(ANTES_SITUACION)
    lista.append(situacional((ficha or {}).get('trabajo') or ''))
    if (ficha or {}).get('sin_experiencia'):
        lista.append(E_VIDA)
    lista.extend(CIERRE_PREGUNTAS)
    return lista


def es_sin_experiencia(texto: str) -> bool:
    t = ' '.join((texto or '').lower().split())
    if t in ('no', 'nunca', 'nop', 'nope'):
        return True
    claves = (
        'nunca he',
        'no he trabajado',
        'no he tenido',
        'primera vez',
        'no trabajo',
        'aún no',
        'aun no',
    )
    return any(c in t for c in claves)


# Guion de demostración: mezcla respuestas cortas (para profundizar) y concretas.
DEMO = (
    'Quiero trabajar en una tienda, vendiendo.',
    'Sí, vendí empanadas con mi mamá los fines de semana y ayudé en la finca.',
    'Hablar con la gente y madrugar.',
    'no',
    'Soy Julián, me gusta vender y atender gente. Busco una tienda cerca de mi casa.',
    'Porque me gusta hablar con clientes y ya vendí en la calle.',
    'bien',
    'Un sábado se nos acabó el queso. Yo fui a la tienda del pueblo, compré más y seguimos vendiendo. Vendimos todo.',
    'En la finca se dañó una manguera. La amarré con alambre para que no se perdiera el agua hasta que llegó mi tío.',
    'Con mi mamá: ella cocina, yo cobro y atiendo. A veces nos peleamos por el cambio y yo anoté las ventas en un cuaderno.',
    'Aprendí a cobrar rápido. Mi primo me enseñó y al otro día yo cobraba solo.',
    'Una vez di mal el cambio. Se lo dije a la señora, le pedí perdón y le di lo que faltaba. Después anotaba cada venta.',
    'Le pregunto por qué le parece caro y le muestro lo que incluye. Si no le alcanza, le ofrezco una porción más pequeña.',
    'Porque ya vendí, sé madrugar y se me da hablar con la gente.',
    'Quisiera saber el horario, si pagan a tiempo y cómo es el primer mes en la tienda.',
    'sí',
    'Vendí empanadas: yo cobraba, anotaba y devolvía el cambio. Un sábado se acabó el queso, fui a comprar y seguimos. Vendimos todo.',
    'La manguera se dañó. La amarré con alambre para no perder el agua. El cultivo no se secó. Ahora reviso las mangueras cada tarde.',
)
