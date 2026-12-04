# Informe R6 — Panel / Medir (admin analítica)

**Rama:** `slice/r6-panel-extract`  
**Base:** `origin/main` (`f55bfe84`)  
**Alcance:** solo movimiento; sin cambio de comportamiento.

## Extractos (movimiento puro)

| Commit | Módulo nuevo | Origen |
|--------|--------------|--------|
| 1 | `core/admin_vistas/dashboard_unificado_retencion.py` | Rama `tab=retencion` de `_construir_dashboard_unificado_contexto` |
| 2 | `core/admin_vistas/dashboard_unificado_detalle.py` | Bloque `incluir_detalle` (tablas estudiantes/clientes/tickets) |
| 3 | `core/admin_vistas/dashboard_unificado_metricas.py` | Querysets + KPIs + pulso/NPS |
| 4 | `core/admin_vistas/snapshot_panel_acciones.py` | CTAs operativos del Inicio |
| 5 | `core/admin_vistas/snapshot_panel_cobertura.py` | Mapa/cobertura + feed actividad |
| 6 | `core/admin_vistas/snapshot_panel_cierre.py` | WA 24h, cola, KPIs finales del snapshot |

**Reexports / callers:** sin cambio de rutas públicas. `core/views/admin_panel.py` sigue importando `_construir_dashboard_unificado_contexto` desde `dashboard_unificado.py`. `views_admin_panel.build_panel_snapshot` sigue usando `_build_panel_snapshot_uncached` en `panel_snapshot.py`.

## Líneas (funciones grandes, AST)

| Función | Antes | Después |
|---------|------:|--------:|
| `_construir_dashboard_unificado_contexto` | ~578 | **258** |
| `_build_panel_snapshot_uncached` | ~590 | **188** |
| `_dashboard_metricas_filtradas` | — | 233 *(pendiente 2.º corte querysets/totales)* |
| `_panel_snapshot_armar_respuesta` | — | 229 *(pendiente 2.º corte WA vs KPI dict)* |

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK (0 issues) |
| `makemigrations --check --dry-run` | Drift esperado `0219_alter_plantillameta_tipo` (ignorado por regla de slice) |
| `ruff check --select F821` (archivos tocados) | OK |
| `scripts/ratchet_complejidad.py --archivo …` | `_construir_*` y `_build_panel_*` ya no figuran como monolito; nuevas funciones >150 documentadas arriba |
| Tests `core.tests_domains_dashboard`, `core.tests_admin_panel`, `core.tests_programa_admin_reportes`, `core.tests_nps_cierre_admin`, `analytics.tests_ops_export` | **No ejecutados en este entorno:** timeout PostgreSQL (`localhost:5433` / `127.0.0.1:5432`). Correr en máquina con `eki-test-pg` y `eki_venv311`. |

## Fuera de alcance (respetado)

- `campana_meta.py`, `campanas.py`, `plantilla_meta*`, webhook, portal, `certificado_service.py`, `canal/envios.py`.

## Push

`git push -u origin slice/r6-panel-extract` (sin merge a `main`, sin deploy).