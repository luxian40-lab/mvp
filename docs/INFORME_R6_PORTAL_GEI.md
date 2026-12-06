# Informe R6 — extracto GEI `portal/views_gei.py`

Worktree: `C:\Users\luxia\eki_wt\r6_portal_gei`  
Rama: `slice/r6-portal-gei` (FF desde `origin/main` al cerrar).

## Alcance (solo movimiento)

| Módulo | Símbolos movidos |
|--------|------------------|
| `portal/views_gei.py` (nuevo) | `_resumen_gei_portal`, `portal_gei`, `portal_gei_exportar`, `portal_gei_sandbox`, `portal_gei_sandbox_editar`, `portal_gei_detalle`, `portal_gei_formularios`, `portal_gei_formulario_editar`, `portal_gei_parametros` |

- `portal/urls.py`: rutas `/portal/gei/*` → `views_gei` (patrón `views_eki_ops`).
- `portal/views.py`: helpers compartidos (`_portal_org`, `portal_login_required`, `_modulo_facilitador_ia` para `/portal/conocimiento/`); `dashboard` importa `_resumen_gei_portal` desde `views_gei` (lazy).
- `parse_filtros_gei` permanece en `views.py` para `portal_reportes`.
- Fuera de alcance: `campanas_lista` / `campana_detalle`, dashboard excel, `core/territorio`.

## Líneas (`portal/views.py`)

| Estado | Líneas (aprox.) |
|--------|-----------------|
| Baseline `origin/main` | 1936 |
| Tras extracto GEI | 1642 (`views.py`) + 305 (`views_gei.py`) |

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK |
| `python manage.py makemigrations --check --dry-run` | **SKIP** — drift conocido `0219` |
| Import smoke `portal.views` + `portal.views_gei` + `urlpatterns` | OK |
| `portal.tests_gei_sandbox`, `portal.tests_portal_config`, `portal.tests` (GEI) | **NO EJECUTADO** — timeout PG `localhost:5433`; revalidar con `mvp_project.settings_test` |
| Contratos línea principal / línea 2 | N/A |

## Smoke manual (QA)

- `/portal/dashboard/` org con módulo GEI.
- `/portal/gei/`, exportar, sandbox, detalle, formularios, parámetros.