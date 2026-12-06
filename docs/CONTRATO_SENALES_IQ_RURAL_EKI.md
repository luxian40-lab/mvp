# Contrato de señales IQ Rural (comité v0)

**Bloque 8 — estabilización eki** · **Versión:** 0.1 · **Fecha:** diciembre 2026  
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

## Gobierno

- Cambios de definición de dimensión o de k requieren revisión de comité y nueva versión de este documento.
- Cualquier publicación externa del IQ Rural exige principio 10 de la visión tecnológica: definición versionada, inputs auditables y cobertura declarada.