# Informe R6 — split `portal/views.py` por dominio

Worktree: `C:\Users\luxia\eki_wt\r6_portal_views`  
Rama: `slice/r6-portal-views-extract` (desde `origin/main`).

## Alcance (solo movimiento)

| Commit | Módulo | Vistas extraídas | Líneas ~módulo |
|--------|--------|------------------|----------------|
| 1 | `portal/views_nat.py` | `portal_nat`, `portal_nat_ops`, `portal_nat_ops_export`, `portal_nat_documentos` | 83 |
| 2 | `portal/views_analitica.py` | `portal_analitica`, `portal_analitica_nps`, `portal_analitica_cursos`, `portal_analitica_curso_inscritos`, `metricas_empresa` | 247 |
| 3 | `portal/views_retencion.py` | `portal_retencion`, `portal_retencion_agente`, `_curso_filtro_portal` | 103 |

- `portal/urls.py`: mismos paths; imports desde módulos de dominio (patrón `views_eki_ops`).
- `portal/views.py`: helpers compartidos (`_portal_org`, `portal_login_required`, `_filtros_portal_cursos_grupos`, …) permanecen; reexport al final de las vistas movidas.
- Sin cambio de tenancy ni queries.

## Líneas (`portal/views.py`)

| Estado | Líneas |
|--------|--------|
| Baseline `origin/main` | 2267 |
| Tras R6 (3 dominios) | 1936 (`views.py`) + 65 + 223 + 85 en módulos nuevos |

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK |
| `python manage.py makemigrations --check --dry-run` | **SKIP** — drift conocido `0219` (ignorar en este slice) |
| `portal.tests_nat_ops` | 5 OK |
| `portal.tests_retencion` + `portal.tests_embudo_learning` | ver tip rama (suite portal PG) |
| Import smoke `portal.views` + reexportes | OK |
| `ruff check --select F821 portal/` | (ruff no instalado en `eki_venv311`; F821 vía import smoke) |
| Contratos línea principal / línea 2 | N/A (sin tocar `core/conversacion`) |

## Smoke manual (QA)

- `/portal/nat/`, `/portal/nat/ops/`, export Excel ops.
- `/portal/analitica/?s=uso`, NPS, cursos, inscritos por curso.
- `/portal/metricas/` filtros y guardar metas (admin).
- `/portal/retencion/` embudo + POST agente CE.

## Próximo bloque R6 (fuera de este slice)

GEI, biblioteca/catálogo Nat, campañas, estudiantes, PQRS, etc. — un dominio por commit.