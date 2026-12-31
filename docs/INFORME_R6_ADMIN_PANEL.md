# Informe R6 — `core/views/admin_panel.py` (handlers)

**Rama:** `slice/r6-admin-panel-extract`  
**Base:** `slice/r6-panel-extract` tip (`9cc3d209`) — builders dashboard/snapshot ya extraídos en esa rama.  
**Worktree:** `C:\Users\luxia\eki_wt\r6_admin_panel`  
**Alcance:** solo movimiento de handlers/helpers; sin cambio de comportamiento.

## Commits (uno por handler / bloque)

| # | Commit | Qué se movió |
|---|--------|----------------|
| 1 | `3f079c60` | Helpers analítica → `admin_panel_analitica_helpers.py` |
| 2 | `119b9635` | `dashboard_unificado` + `dashboard_unificado_resumen_data` → `admin_panel_dashboard.py` |
| 3–20 | `0fee1cfb` … `8e8da3ab` | Un commit por vista (bot comercial, redirects, importar, reportes, Twilio, calendario, conversaciones, chat prueba, email, curso IA por pasos) |
| 21 | `fc7bb47e` | `admin_panel.py` queda hub de reexport |

**Tip:** `fc7bb47eed89ed27a86304f87f1e710b99acc60e`

## Líneas

| Archivo | Líneas (aprox.) |
|---------|----------------:|
| `admin_panel.py` (antes, en `9cc3d209`) | **990** |
| `admin_panel.py` (hub reexport) | **47** |
| `admin_panel_analitica_helpers.py` | 117 |
| `admin_panel_dashboard.py` | 45 |
| `admin_panel_bot_comercial.py` | 63 |
| `admin_panel_redirects.py` | 19 |
| `admin_panel_importar_prospectos.py` | 81 |
| `admin_panel_descargar_reportes.py` | 152 |
| `admin_panel_probar_twilio.py` | 119 |
| `admin_panel_calendario.py` | 28 |
| `admin_panel_conversaciones.py` | 40 |
| `admin_panel_chat_prueba.py` | 62 |
| `admin_panel_test_email.py` | 21 |
| `admin_panel_curso_ia.py` | 261 |

## Reexports

- `core/views/__init__.py` sin cambios (sigue apuntando a `core.views.admin_panel.<nombre>`).
- `core/admin_vistas/dashboard_unificado.py` sigue importando helpers desde `core.views.admin_panel` (reexportados).

## Fuera de alcance (respetado)

`panel_snapshot.py`, `snapshot_panel_*`, `dashboard_unificado*.py` (builders), `estudiantes.py`, `portal/views.py`, `bot_comercial` (webhook), `home_data.py`, `dashboard_avanzado.py`.

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK |
| `makemigrations --check --dry-run` | Drift esperado `0219_alter_plantillameta_tipo` (ignorar en slice) |
| `scripts/ratchet_complejidad.py --archivo core/views/admin_panel.py` | Sin funciones grandes en el hub |
| `python manage.py test core.tests_domains_dashboard core.tests_admin_panel core.tests_programa_admin_reportes --keepdb` | **34 OK** (local SQLite; preferir PG `eki-test-pg` en CI) |

## Corrección posterior (30 de diciembre de 2026)

La extracción dejó atrás `@staff_member_required` en 15 vistas. Se restauró y lo cubre `core/tests/test_admin_rutas_protegidas.py`.

## Push

```bash
git push -u origin slice/r6-admin-panel-extract
```

Sin merge a `main`, sin deploy.