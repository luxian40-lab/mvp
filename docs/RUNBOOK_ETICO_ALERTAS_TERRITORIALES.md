# Runbook ético y operativo de alertas territoriales

**Estado:** borrador para aprobación. 30 de diciembre de 2026.  
**Base:** principio 5, capítulo 14 y mes 8 de `docs/VISION_TECNOLOGICA_EKI_2026_2035.md`; `docs/CONTRATO_SENALES_IQ_RURAL_EKI.md`.  
**Responsable de aprobarlo:** por definir.

## 1. Alcance

- Solo se registran señales de **plagas** (`agro.*`) y **barreras de empleo** (`empleo.*`).
- La salud de personas queda bloqueada. Abrirla exige consentimiento específico, contrato y un actor sanitario competente, todo por escrito.
- Mientras este runbook no esté aprobado y haya un piloto autorizado, toda señal y alerta es **interna de eki**. No sale a clientes, portal, WhatsApp ni instituciones.

## 2. Datos que se guardan

| Se guarda | No se guarda |
|-----------|--------------|
| Tipo de señal, municipio (DIVIPOLA), organización, fecha, confianza | Texto o fragmentos del mensaje |
| Palabra clave del diccionario que activó la regla | Nombre, teléfono o cédula |
| Seudónimo de la persona, para contarla una sola vez | Coordenadas o vereda |

El seudónimo sigue siendo dato personal. No se comparte y no se usa para buscar a la persona. Una misma persona aporta como máximo una señal por tipo cada 24 horas.

## 3. Usos prohibidos

- Identificar o intentar identificar a quien originó una señal.
- Usar señales para evaluar, sancionar o negar crédito, cupos o servicios a una persona.
- Vender o entregar datos individuales o seudonimizados.
- Presentar una alerta como diagnóstico o como dato oficial del municipio.
- Publicar cifras de grupos con menos de 10 personas.

## 4. Qué hacer cuando salta una alerta

Los estados son los de `AlertaTerritorial`. Ninguna transición es automática después de *detectada*.

| Paso | Quién | Qué hace | Estado |
|------|-------|----------|--------|
| 1. Detectar | Sistema | Agrupa personas distintas con la misma señal en el mismo municipio y ventana. El uso de un asesor (`oficio.*`) no abre alertas. | detectada |
| 2. Validar | Ops o Data | Revisa la lista de la sección 5. | validada o cerrada |
| 3. Comunicar | Dueño de cuenta | Solo canal interno. Incluye tipo, municipio, ventana, número de personas y confianza. | comunicada |
| 4. Actuar | Producto o Contenido | Acción interna, por ejemplo reforzar contenido de Nat. Se anota qué se hizo. | accionada |
| 5. Cerrar | Ops | Anota el resultado: confirmada en campo, falsa alarma o sin confirmar. | cerrada |

Plazo propuesto para validar: dos días hábiles.

## 5. Lista de validación

1. ¿El conteo es de personas distintas (`EKI_TERRITORIO_K_PERSONAS` encendido)?
2. ¿Pueden ser fichas de prueba o un simulacro interno?
3. ¿Hubo esa semana una clase, campaña o recordatorio sobre el mismo tema? Una lección sobre roya produce preguntas sobre roya.
4. ¿Las señales llegaron demasiado juntas o con el mismo patrón, como si alguien las coordinara?
5. ¿La palabra clave pudo activarse por otro sentido? «Enfermedad» o «mancha» son ambiguas.
6. ¿Hay una segunda fuente, como un boletín técnico o el coordinador de campo?

Si hay duda, se cierra como *sin confirmar*. Para confirmar en campo se pregunta por la zona en general, nunca por lo que escribió una persona.

## 6. Antes de mostrar algo afuera

Se necesitan todas estas condiciones:

- Este runbook aprobado, con responsables nombrados.
- `DATA_LAKE_PSEUDO_SALT` con un valor secreto propio.
- `EKI_TERRITORIO_K_PERSONAS` encendido y mínimo de 10 personas para cualquier cifra externa. El mínimo de 3 de las alertas es solo interno.
- Autorización de tratamiento que cubra el uso territorial agregado y acuerdo escrito con la organización.
- Precisión del clasificador medida sobre un conjunto etiquetado a mano, con la meta fijada antes de medir.
- Al menos una alerta interna confirmada en campo.

Toda comunicación externa dice que es un patrón entre participantes de eki, cuántas personas lo sustentan y en qué periodo.

## 7. Incidentes

| Situación | Respuesta |
|-----------|-----------|
| Falsa alarma repetida o ruido | Apagar `EKI_SENALES_ASESORES` o `SENAL_PERSISTIR_SENALES`. Cerrar las alertas abiertas. |
| Dato personal en una señal o vista | Apagar `EKI_IQ_RURAL_AGREGADOS_ENABLED` y `EKI_SENALES_ASESORES`, avisar a quien responda por datos personales y seguir el procedimiento de incidentes de la Ley 1581. |
| Alerta comunicada por error | Corregir por el mismo canal el mismo día y dejar registro. |
| Una persona pide borrar sus datos | Se atiende por el canal de habeas data, incluidas sus señales seudonimizadas. |

## 8. Pendiente de decidir

- Quién aprueba el runbook y quién valida alertas.
- Cuánto tiempo se conservan las señales.
- Metas de precisión del clasificador.
- Organización piloto para la familia de plagas.
