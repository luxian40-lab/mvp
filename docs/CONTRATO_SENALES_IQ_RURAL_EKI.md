# Contrato de señales IQ Rural (comité v0)

**Bloque 8 — estabilización eki** · **Versión:** 0.2 (propuesta para comité) · **Fecha:** 30 de diciembre de 2026  
**Alcance:** hechos agregables listos para un futuro índice territorial. **No** calcula IQ Rural, **no** publica ranking ni pesos.

## Propósito

Fijar reglas de comité para contar señales y hechos territoriales que podrían alimentar el *Índice de Inteligencia y Calidad Territorial Rural de eki* (IQ Rural), reutilizando `SenalTerritorial`, `AlertaTerritorial` y `EventOutbox` sin ampliar el Event Engine ni abrir zonas nuevas del Data Lake.

Referencia conceptual: capítulo 14 y [Apéndice C de la visión tecnológica](./VISION_TECNOLOGICA_EKI_2026_2035.md#apéndice-c--nota-sobre-el-término-iq-rural). Implementación de agregación: `core/analitica/agregado_territorial.py`.

## Dimensiones v0 (solo definición, sin pesos)

En v0 se **nombran** cuatro dimensiones observables; no hay ponderación, normalización ni ranking entre territorios.

| Dimensión | Qué resume (v0) | Fuentes previstas |
|-----------|-----------------|-------------------|
| **Actividad formativa** | Movimiento de formación y avance en territorio | Eventos `forma.*`, `curso.*`, `progreso.*`, `certificado.*` |
| **Retención** | Persistencia y riesgo de abandono agregado | Eventos `retencion.*`, `abandono.*`, `persistencia.*` |
| **Salud de entrega** | Calidad del canal y entregas WA | Eventos `entrega.*`, `wa.*`, `canal.*`, `mensaje.*` |
| **Densidad de señales** | Volumen de `SenalTerritorial` tipadas en ventana | Tabla `SenalTerritorial` |

Los conteos por dimensión son **descriptivos** para calibración interna en admin; no constituyen el índice.

## Unidad territorial y cobertura

- Identificador canónico: código DIVIPOLA de **municipio** (5 dígitos), alineado con `territory_id` en modelos existentes.
- **k-anonimato k = 10** (`EKI_IQ_RURAL_K`, default 10). Distinto del k=3 de correlación de alertas en `correlacionar_clusters` (Event Engine v0).
- Si el conteo en municipio **n &lt; k**: intentar agregación a **departamento** (prefijo DIVIPOLA de 2 dígitos del municipio).
- Si en departamento **n &lt; k**: respuesta `estado: cobertura_insuficiente` sin cifras descriptivas.
- **Hecho sin `territory_id` no entra.** No se infiere ni inventa municipio.
- Sin consentimiento explícito para uso territorial **agregado publicado**, los agregados quedan en **calibración interna admin** (`EKI_IQ_RURAL_AGREGADOS_ENABLED=false` por defecto).

## Supresión complementaria

Además del umbral k, se suprime cualquier cifra que habilite reidentificación por resta:

1. **Dos ventanas:** si `|n_ventana_a − n_ventana_b| &lt; k`, no se devuelve la diferencia ni desgloses que la expongan.
2. **Dos organizaciones:** si `|n_org_a − n_org_b| &lt; k`, no se devuelve la diferencia entre orgs en el mismo territorio.

Esto complementa el k-anonimato del conteo total; no sustituye la correlación existente en `core/agentes/event_engine.py`.

## Privacidad y publicación

- Teléfono, nombre y payload identificable **nunca** aparecen en respuestas de agregado.
- La salida incluye solo conteos, nivel territorial aplicado, ventana y metadatos de cobertura.
- **No** hay índice publicado, pesos, ranking ni IQ numérico en este bloque.
- Auditoría de consulta (quién consultó, territorio, timestamp) es independiente del `AuditLog` de certificados.

## Modelos y límites técnicos

| Componente | Uso en v0 |
|------------|-----------|
| `SenalTerritorial` | Conteo principal y dimensión densidad |
| `EventOutbox` | Hechos con `territory_id` y `pii_class` compatible; emisión homogénea vía `core.analitica.hecho_outbox.emitir_hecho_outbox` |
| `AlertaTerritorial` | Sin cambios; correlación v0 intacta |
| Event Engine nuevo | **Fuera de alcance** |
| Data Lake / serving nuevo | **Fuera de alcance** |
| Cálculo IQ Rural publicado | **Fuera de alcance** |

## Configuración

| Variable | Default | Efecto |
|----------|---------|--------|
| `EKI_IQ_RURAL_K` | `10` | Umbral k-anonimato para agregados |
| `EKI_IQ_RURAL_AGREGADOS_ENABLED` | `false` | Habilita consulta de agregados (calibración) |
| `EKI_TERRITORIO_K_PERSONAS` | `false` | Aplica la versión 0.2: conteo por persona y eventos `aprendizaje.*` |
| `EKI_SENALES_ASESORES` | `false` | Señal de los cinco asesores y clasificador en sombra sobre sus turnos |
| `DATA_LAKE_PSEUDO_SALT` | valor público del repo | Sal del seudónimo. Debe ser secreta en producción |

## Gobierno

- Cambios de definición de dimensión o de k requieren revisión de comité y nueva versión de este documento.
- Cualquier publicación externa del IQ Rural exige principio 10 de la visión tecnológica: definición versionada, inputs auditables y cobertura declarada.
## Versión 0.2 (propuesta)

Rige solo con `EKI_TERRITORIO_K_PERSONAS=true`. Apagado, sigue la 0.1. Implementación en `core/analitica/personas_territorio.py`.

### Unidad de conteo

- `n` y cada dimensión cuentan **personas distintas**. Diez eventos de una persona valen uno.
- Se usa el seudónimo `actor_pseudo` de `EventOutbox` y `metadata.actor` de `SenalTerritorial`. Las filas anónimas o del sistema no suman, incluidas las señales anteriores a la activación.
- Una dimensión con entre 1 y k-1 personas se devuelve vacía (`None`).
- Las alertas de `correlacionar_clusters` y el panel interno también cuentan personas. `ALERTA_TERRITORIAL_MIN_K` (3) es solo para uso interno.
- Las señales `oficio.*` miden uso de un asesor y no abren alertas.

### Eventos reales por dimensión

Producción emite `aprendizaje.*`. Se suman a los prefijos de la 0.1:

| Dimensión | Eventos |
|-----------|---------|
| Actividad formativa | `contenido_enviado`, `listo_recibido`, `evaluacion_respondida`, `modulo_iniciado`, `modulo_completado`, `reto_planteado`, `reto_respondido` |
| Retención | `recordatorio_enviado`, `recordatorio_respondido` |
| Salud de entrega | `media_entregada`, `media_fallida` |

Cada cifra dice cuántas personas tuvieron al menos un evento de esa dimensión. Todavía no distingue éxito de falla.

### Señales de asesores

Con `EKI_SENALES_ASESORES=true` (y `EKI_HECHO_OFICIO_ENABLED=true`):

| Asesor | Señal de uso | Clasificador en sombra |
|--------|--------------|------------------------|
| Nat | `oficio.nat` | `agro.*` |
| Coach | `oficio.coach` | `empleo.*` |
| Innovación e IA | `oficio.ia_campo` | `empleo.*` |
| Ventas | `oficio.ventas` | Sin familia en la taxonomía v0 |
| Finanzas | `oficio.finanzas` | Sin familia en la taxonomía v0 |

El mensaje se clasifica en memoria y no se guarda. Desde esta versión ninguna señal guarda fragmentos de texto, con o sin interruptor. Con conteo por persona se guarda una señal por persona y tipo cada 24 horas.

### Municipio

- `portal/geo_texto_libre.py` reconoce formas como «La Plata Huila», campos invertidos, «Bogotá D.C.» y errores leves de escritura. Solo actúa cuando el catálogo no encontró el municipio. Si el nombre es ambiguo, queda sin código.
- Las fichas existentes se corrigen con `python manage.py normalizar_ubicaciones_estudiantes` (simula) y luego `--apply`. El comando reemplaza el texto original por el nombre oficial, así que conviene guardar antes la salida de la simulación. Los eventos ya emitidos no se reescriben.
- `python manage.py cobertura_territorial --dias 30` muestra por organización cuántas personas activas tienen municipio reconocido.
- Cada cohorte nueva debe traer municipio y departamento en columnas separadas, o entrar por el formulario de registro de la línea 3, que ya pide municipio.

### Orden de activación

1. Definir un `DATA_LAKE_PSEUDO_SALT` secreto y largo en el entorno. Cambiarlo después parte a cada persona en dos seudónimos e infla los conteos mientras convivan ambos en la misma ventana. Si ya hay eventos con la sal nueva y la vieja en la misma ventana, esperar a que pase la ventana o recalcular los seudónimos de `EventOutbox`.
2. Desplegar y corregir las fichas existentes.
3. Encender `EKI_TERRITORIO_K_PERSONAS`.
4. Encender `EKI_SENALES_ASESORES`.
5. Encender `EKI_IQ_RURAL_AGREGADOS_ENABLED` solo para calibración interna.

El manejo de alertas está en `docs/RUNBOOK_ETICO_ALERTAS_TERRITORIALES.md`.
