# Un solo eki, sin menú

**Fecha:** 30 de diciembre de 2026  
**Estado:** pasos 0 y 1 construidos y apagados por defecto (ver sección 9). Los pasos 2 a 4 siguen como propuesta.  
**Origen:** propuesta de experiencia conversacional revisada contra el código en producción (`6fb962de`) y el smoke de la línea 1 del 30 de diciembre.

## 1. La idea

La persona habla con un solo asistente, **eki**, que se presenta como inteligencia artificial. Por dentro siguen trabajando los cinco especialistas. En vez de elegir en un menú, la persona cuenta lo que necesita por texto, audio o foto, y eki decide quién responde.

El objetivo es que más gente termine el primer módulo, vuelva al día siguiente y haga preguntas propias. La asesoría hoy casi no se usa: en los últimos 90 días, cada especialista atendió como mucho a cinco teléfonos, contando las pruebas internas.

### Alcance

| Línea | Entra | Cómo |
|-------|-------|------|
| L1 (completa) | Sí | Primer piloto. |
| L3 (registro) | Sí | Después del registro. El Flow y la elección de curso tras el «Listo» se quedan como están. |
| L2 (solo cursos) | No | Sigue sin asesores. |

## 2. Lo que ya existe

| Necesidad | Pieza actual | Estado en producción |
|-----------|--------------|----------------------|
| Preguntar en vez de elegir especialista | `core/lineas/principal/derivar_asesoria.py` | Encendido (`EKI_ASESORIA_PREGUNTA`) |
| Charla de entrada sin gastar cupo | `core/lineas/principal/entrada_asesoria.py` | Encendido (`EKI_ASESORIA_ENTRADA`) |
| Contexto común: ficha, organización, curso, región, último asesor | `core/lineas/principal/contexto_asesoria.py` | Encendido (`EKI_ASESORIA_CONTEXTO`) |
| Medir si el enrutador acierta | `core/lineas/principal/derivaciones.py` | Disponible |
| Duda dentro de la lección, sin gastar cupo ni avanzar | `core/conversacion/turno_leccion.py` | Encendido (`EKI_TURNO_LECCION_COMPANERO`) |
| Proteger reto final y nota de cierre | `core/lineas/principal/reto_guarda.py` | Disponible |
| Avance en texto («Parte X de Y») | `core/curso/frase_progreso.py` | Encendido (`EKI_FRASE_PROGRESO_TURNO`) |
| Recordatorios por inactividad | `core/avisos/recordatorio_curso.py` | En uso |
| Señal interna por especialista y municipio | `core/analitica/senal_oficio.py` | Encendido, solo coach y nat, sin señales todavía |

El plan extiende estas piezas. No hace falta un enrutador nuevo ni otro motor de recordatorios.

## 3. La experiencia propuesta

### 3.1 Un solo eki

- La persona ve el nombre **eki**. En el primer contacto se dice con claridad que es un asistente de inteligencia artificial.
- Agrónomo, Ventas, Finanzas, Coach e Innovación e IA siguen existiendo por dentro, con su conocimiento y su etiqueta en los registros.
- Desaparece la lista de especialistas. La palabra *asesoria* sigue funcionando.
- Un mensaje corto de seguimiento («¿y cuánto le echo?») se queda con el último especialista.
- Si no está claro el tema, eki hace una sola pregunta corta sobre el caso. Si sigue sin estar claro, responde el especialista más probable o el último. Hoy la repregunta enumera temas y luego cae en la lista, así que hay que cambiar ese respaldo.
- El cierre actual nombra a otro especialista («lo vemos con Finanzas: escriba *finanzas*»). Pasa a ofrecer el tema: «Si quiere, también miramos los números».
- Todos hablan con el mismo tono. Ver la decisión pendiente en la sección 7.

### 3.2 Primero ayudar

A quien llega sin curso activo, eki le pide que cuente, en audio o con una foto, qué le preocupa en la finca o el negocio. Responde primero y después sugiere un curso relacionado. La foto depende de que el especialista elegido sepa leerla; hay que verificarlo antes de prometerla en el saludo.

### 3.3 Dos botones en lugar del menú

La propuesta original traía tres botones: *Seguir*, *Tengo una duda* y *Mi avance*. Se recomiendan dos, **Seguir** y **Tengo una duda**, con el avance escrito en el mismo mensaje, aprovechando la frase «Parte X de Y».

| Situación | Qué pasa |
|-----------|----------|
| Tiene curso activo y saluda | eki dice en qué parte va y muestra los dos botones. |
| Pulsa *Seguir* | Continúa el curso, igual que *Continuar* hoy. |
| Pulsa *Tengo una duda* | eki pide la pregunta. |
| Escribe o manda audio libre | Va al enrutador. |
| La duda es de la lección | Responde el tutor del curso. No gasta cupo. |
| La duda es de asesoría | Responde el especialista. Gasta cupo según el plan. |
| No tiene curso y quiere estudiar, o escribe *cursos* | Se abre el carrusel. |

Reglas que no cambian:

- El carrusel sigue siendo la forma de elegir curso.
- *listo*, *continuar*, *menu*, *asesoria* y *ayuda* siguen funcionando. *menu* queda como salida de emergencia.
- Si el curso espera una respuesta (reto, evaluación A–D, nota de cierre, confirmación o corrección de datos), ese estado tiene prioridad sobre el enrutador.
- Un mensaje libre nunca avanza el curso.
- PQRS y el reenvío de material siguen atendiendo antes que el enrutador.
- El cupo mensual de cursos y de preguntas es el mismo y se comparte entre líneas.

### 3.4 Historial compartido

Hoy cada especialista lee solo su propio historial, y el de Nat vive aparte bajo `BOT_COMERCIAL`. Se propone un resumen corto y común de los últimos turnos: tema, qué se recomendó y qué quedó pendiente. El resumen se limita a la misma persona y organización, y respeta la política de conservación de datos.

### 3.5 Recordatorios con final

| Momento | Mensaje |
|---------|---------|
| Unas 20 horas después del último mensaje | Recordatorio dentro de la ventana de 24 horas, con *Seguir*. |
| Día 3 | Plantilla aprobada de Meta. |
| Día 7 | «¿Qué lo frenó?» con *Tiempo*, *No entendí* y *No me sirve*. |
| Después | Se detiene hasta que la persona vuelva a escribir. |

El recordatorio actual ya tiene un tope (tres envíos por defecto) y reinicia la cuenta cuando la persona escribe. Lo que falta es el envío por horas dentro de la ventana, intervalos distintos entre avisos y un mensaje diferente en cada paso. Hoy se configura en días, con intervalo fijo, hora fija y una sola plantilla. El editor de plantillas admite dos botones, así que el día 7 necesita un tercer botón en el editor o preguntar en texto y mostrar los tres botones cuando la persona responda. Las horas y los días van en configuración.

### 3.6 Lecciones cortas

Menos de tres minutos, una idea y una acción para la finca. Se prueba primero en un solo curso. Es trabajo de contenido y puede avanzar en paralelo.

## 4. Orden de trabajo

Cada paso es un corte independiente, con su interruptor apagado por defecto.

| Paso | Trabajo | Listo cuando |
|------|---------|--------------|
| 0 | Medir dónde se cae la gente hoy | Hay línea base por paso y por línea. |
| 1 | Dos botones y texto libre al enrutador | El piloto usa los botones y ningún estado del curso pierde respuestas. |
| 2 | Un solo eki e historial compartido | Cambiar de tema no obliga a repetir la historia. |
| 3 | Recordatorios de 20 h, 3 y 7 días | Salen como máximo tres y se detienen al responder. |
| 4 | Un curso piloto más corto | Se compara su abandono con la versión anterior. |

«Primero ayudar» entra con el paso 1 o 2, según lo que muestre la medición.

### Qué resolver en el paso 0

- Los mensajes de entrada del menú solo quedan en `MetaWebhookEvento`, sin línea, y los de entrada del curso no guardan `phone_id`. Sin corregir eso no se puede comparar L1 con L3.
- Excluir las fichas de prueba y separar los cierres hechos por operación de los hechos en el chat.
- Con el enrutador nuevo, registrar la decisión tomada (lección, especialista, repregunta) sin guardar el texto.

## 5. Piloto

Dos semanas con 20 a 30 personas y cinco llamadas al cierre.

| Métrica | Definición propuesta |
|---------|----------------------|
| Primer módulo terminado | Personas que completan el módulo 1 sobre las que lo inician. |
| Regreso al día siguiente | Personas que escriben al día siguiente de su primer día. |
| Pregunta propia | Personas que hacen al menos una pregunta con sus palabras. |
| Paso de abandono | Último paso alcanzado por quien deja de escribir. |
| Acierto del enrutador | Revisión manual de una muestra de derivaciones. |
| Costo | Llamadas al modelo por persona activa. |

Con 20 a 30 personas el resultado orienta, pero no prueba una diferencia pequeña. Las metas se fijan antes de empezar, con la línea base del paso 0. Conviene comparar contra un grupo parecido de la misma época.

## 6. Reglas técnicas y riesgos

Se siguen las reglas de `docs/PLAN_MODULARIDAD_EKI.md`:

- Capacidad nueva en `PerfilLinea`, apagada por defecto, más una lista de organizaciones o personas piloto para no cambiar toda la línea.
- Entra como puerta o handler. No se toca `_procesar_twilio_webhook_cuerpo` ni se parte `continuar_leccion`.
- Envío solo por el Sender, sin marcadores de texto nuevos. Umbrales de Meta en settings.
- Contratos de las tres líneas en verde.

| Riesgo | Cuidado |
|--------|---------|
| El enrutador se traga la respuesta de un reto | Ampliar `reto_guarda.py` a todos los estados que esperan respuesta. |
| Se gasta cupo por una duda de clase | Si hay duda entre clase y asesoría, gana la clase. |
| Las dudas de clase sin límite disparan el costo | Tope diario configurable y aviso amable al llegar. |
| La respuesta tarda | En el smoke el Coach tardó unos 14 segundos. Medir el tiempo total. |
| Se pierde la señal territorial | Mantener la etiqueta interna del especialista aunque no se muestre. |
| Se pierde la medida de acierto | Hoy se mide cuando la persona cambia de asesor. Sin lista visible hace falta otra señal. |
| `turno_leccion.py` también corre en L2 | El cambio nuevo debe pasar por la capacidad del perfil. |
| Se mezclan datos entre organizaciones | El historial compartido se acota por persona y organización. |

## 7. Decisiones pendientes

1. **Tono.** La propuesta pide *usted*. Hoy AgriCapital recibe *tú* en la lección y *usted* en la asesoría, y el mensaje final del Compañero mezcla ambos. Hay que elegir uno por organización y aplicarlo en todo el chat.
2. **Formador y Compañero.** Decidir si también se presentan como eki o conservan su nombre dentro del curso.
3. **Dos o tres botones.** La recomendación es dos.
4. **Primera respuesta gratis.** Decidir si la ayuda inicial gasta cupo.
5. **Cohorte piloto.** Elegir organización y curso.
6. **Día 7.** Tercer botón en la plantilla o pregunta en dos pasos.

## 8. Relación con otros planes

- `docs/PLAN_PRODUCTO_LO_QUE_HAY.md`: continúa el trabajo sobre el recorrido del alumno.
- Mesa de los cinco oficios: se mantiene por dentro. Cambia solo lo que ve la persona.
- `docs/VISION_TECNOLOGICA_EKI_2026_2035.md`: más preguntas propias significan más señales para las alertas territoriales de 2027. Para que sirvan, cada persona necesita un municipio reconocido y la señal debe cubrir los cinco especialistas.

## 9. Lo construido (pasos 0 y 1)

### Medición

`python manage.py linea_base_recorrido --dias 90 --inactivo 14 [--cliente-id N] [--excluir 1,2]` es de solo lectura y muestra conteos por línea, los pasos donde se detiene la gente y las decisiones del piloto.

- Excluye los teléfonos de prueba que ya excluye la analítica.
- `modulo_1` ignora el módulo 0 y la bienvenida.
- Los cierres se separan por origen.
- Desde este cambio, `MetaWebhookEvento.payload_raw` guarda `phone_id`. En el histórico la línea se deduce del primer mensaje saliente que la tenga.
- `preguntaron` cuenta a quien recibió respuesta de un asesor o del piloto. Puede incluir saludos de asesor.

### Piloto

Código en `core/lineas/principal/dos_botones.py`, como primer paso de `despacho.py`.

| Variable | Default | Uso |
|----------|---------|-----|
| `EKI_DOS_BOTONES_ENABLED` | `false` | Interruptor general |
| `EKI_DOS_BOTONES_ESTUDIANTES` | vacío | Ids de personas piloto, separados por coma |
| `EKI_DOS_BOTONES_CLIENTES` | vacío | Ids de organizaciones piloto. Con ambas listas vacías no entra nadie |
| `EKI_DOS_BOTONES_ESPERA_SEG` | `1800` | Tiempo que se espera la duda tras pulsar el botón |
| `EKI_DOS_BOTONES_DUDAS_DIA` | `10` | Dudas de clase por persona y día |

Decisiones de implementación:

- Aplica en líneas con `menu` y `asesores` (L1 y L3). No se agregó una capacidad nueva al perfil.
- Solo entra quien tiene un curso abierto. Con varios abiertos y ninguno en foco, sigue el flujo de siempre.
- Si el curso espera una respuesta (evaluación, reto, selección, corrección de datos, formulario), el mensaje va al curso aunque la sesión estuviera en el menú.
- Dentro de la lección solo pasan por el enrutador los mensajes con forma de pregunta. Tras pulsar *Tengo una duda*, o desde el menú, pasa cualquier texto libre.
- Después de una respuesta de asesor, los mensajes siguientes siguen con ese asesor hasta pulsar *Seguir* o *Tengo una duda*.
- *cursos* abre lo mismo que *Formación*. En L1, si la persona ya eligió curso ese mes, eso la devuelve a su curso.
- AgriCapital recibe *tú* y el resto *usted* en los textos nuevos.
- Cada decisión queda como evento `piloto.*` en `EventOutbox`, sin texto ni municipio. Las derivaciones a asesor también se anotan en `DerivacionAsesoria`, igual que hoy.

- Si la línea quedó en `curso_finalizado` por un curso anterior y hay otro abierto, el piloto la devuelve a `completado`, igual que hace la inscripción. Así *Seguir* entrega contenido al primer toque.

### Prueba en producción

El bloque de variables de `eki-prod-final` está en el tope de 4096 caracteres (verificado el 30 de diciembre de 2026). Por eso `mvp_project/settings_production.py` enciende el piloto solo para la ficha interna 2478. El resto de las personas sigue con el menú y `settings.py` conserva el default apagado. Una variable explícita en el entorno tiene prioridad.

Para ampliar o apagar el piloto hay que liberar espacio en ese bloque y usar las variables, o cambiar esos dos valores y desplegar.
