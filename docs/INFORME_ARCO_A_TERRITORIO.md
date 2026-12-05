# Informe Arco A — Territorio DIVIPOLA

**Fecha:** 5 de diciembre de 2026  
**Rama:** `slice/arco-a-territorio-divipola`

## Qué

API estable `core.territorio.divipola.resolver_territory_id(municipio, departamento) -> str` que reutiliza el catálogo DANE/DIVIPOLA vía `core.analitica.territorio` / `core.puentes` (sin import directo de `portal` en el helper).

Enriquecimiento **solo en escritura nueva**:

- `publicar_evento(..., municipio=, departamento=)` rellena `territory_id` si venía vacío.
- `registrar_senal_territorial` acepta municipio/depto cuando falta `territory_id`.

## Qué no

- Sin backfill masivo de histórico.
- Sin prender `EKI_IQ_RURAL_AGREGADOS_ENABLED`.
- Sin inventar ID si el texto no mapea.

## Medición de cobertura (método)

Para estimar mapeo: contar estudiantes con `municipio` no vacío y con `territory_id` no vacío tras `aplicar_territorio_estudiante` / comando `normalizar_ubicaciones_estudiantes` (ya existente). Este slice no corre job de producción.

## Tests

`core.tests_territorio_divipola_arco_a` + suite previa `core.tests_territorio`.

## Archivos

- `core/territorio/__init__.py`
- `core/territorio/divipola.py`
- `core/agentes/event_engine.py` (enrich)
- `core/analitica/territorio.py` (reexport)
- `core/tests_territorio_divipola_arco_a.py`
