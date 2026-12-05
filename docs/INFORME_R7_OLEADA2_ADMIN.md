# Informe R7 — oleada 2a (admin Inicio / Medir snapshot)

Rama: `slice/r7-oleada2-admin-panel`  
Worktree: `C:\Users\luxia\eki_wt\r7_panel_ex`  
Base: `origin/main` (`0d3c01f0`, merge oleada 1)

## Objetivo gate

- En archivos tocados: **cero** `except Exception: pass`.
- Cada degradación de KPI (panel sigue cargando) lleva `logger.exception`.
- **No** tocar `core/views/admin_panel.py` (otro agente / R6).
- Sin cambiar comportamiento de métricas (mismos fallbacks numéricos / vacíos).

## Conteo ratchet global

| Métrica | Antes oleada 2a | Después |
|---------|----------------:|--------:|
| `excepts_amplios` | 917 | 917 (sin nuevos `except Exception`; solo logs) |

## Archivos ownership oleada 2a

| Archivo | `except Exception` (antes → después) | Cambio |
|---------|--------------------------------------|--------|
| `core/admin_vistas/panel_snapshot.py` | 2 → 2 | Log en certs y fallback `campanas_7d` |
| `core/admin_vistas/snapshot_panel_cobertura.py` | 3 → 3 | Log en fallback geo (`get_cobertura_global`) |
| `core/admin_vistas/snapshot_panel_cierre.py` | 5 → 5 | Log en `twilio_balance_badge` |
| `core/admin_vistas/snapshot_panel_acciones.py` | 4 → 4 | Ya cumplía (solo verificación) |
| `core/admin_vistas/views_admin_panel.py` | 2 → 2 | Log en `_relativo` y `_gasto_llm_panel` |
| `core/admin_vistas/views_admin_home.py` | 1 → 1 | Ya cumplía (`inicio lineas`) |

**Except sin log (antes):** 6 → **0** en archivos tocados.

No tocado: `core/views/admin_panel.py`, `dashboard_avanzado.py`, `home_data.py`, `snapshot_alertas_ops.py`, `snapshot_ecosistema.py` (fuera de ownership `snapshot_panel_*` + `panel_snapshot`).

## Gates ejecutados

| Gate | Resultado |
|------|-----------|
| `manage.py check` | OK |
| `makemigrations --check --dry-run` | Solo drift conocido `0219` (ignorado) |
| `scripts/ratchet_complejidad.py` | `excepts_amplios` 917 (estable) |
| `core.tests_admin_panel.PanelSnapshotHelpersTests` | 2 OK (SQLite local) |
| Suite Postgres | **No ejecutada**: Docker Desktop apagado (`localhost:5433`) |

## Commits

Un tema por archivo; ver `git log origin/main..HEAD`.