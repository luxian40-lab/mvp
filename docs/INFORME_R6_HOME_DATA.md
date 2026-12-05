# Informe R6 — `core/admin/home_data.py` (Inicio admin)

**Rama:** `slice/r6-home-data-extract`  
**Tip rama:** `ea4d2c97`  
**Base:** `origin/main` (`0d3c01f0`)  
**Alcance:** solo movimiento de builders de `_armar`; sin cambio de cifras ni contratos del Inicio.

## Extractos (movimiento puro)

| Commit | Módulo nuevo | Origen en `_armar` |
|--------|--------------|-------------------|
| 1 | `core/admin/home_data_armar_estudiante.py` | Personas activas, sin progreso, completaron mes, avance (`_avance_promedio`) |
| 2 | `core/admin/home_data_armar_fallos.py` | Conteo envíos SENT fallidos 24 h |
| 3 | `core/admin/home_data_armar_webhook.py` | Agregados Meta webhook + `_errores_recientes` |
| 4 | `core/admin/home_data_armar_conteos.py` | Certs pendientes, plantillas PENDING, módulos borrador |
| 5 | `core/admin/home_data_armar_acciones.py` | Filas «Requiere acción hoy» |
| 6 | `core/admin/home_data_armar_respuesta.py` | Dict final (cifras, chart, errores_tabla, badges) |

**Callers:** sin cambio. `home_para`, `badge_nav`, `estado_lineas` siguen en `core/admin/home_data.py`. Tests importan `_lineas_locales` desde el mismo módulo raíz.

## Líneas (AST / archivo)

| Símbolo / archivo | Antes | Después |
|-------------------|------:|--------:|
| `home_data.py` (total) | ~639 | **460** |
| `_armar` | **199** | **77** |
| `home_data_armar_estudiante.py` | — | 69 (módulo) |
| `home_data_armar_fallos.py` | — | 21 |
| `home_data_armar_webhook.py` | — | 55 |
| `home_data_armar_conteos.py` | — | 38 |
| `home_data_armar_acciones.py` | — | 65 |
| `home_data_armar_respuesta.py` | — | 66 |
| `except` en `home_data.py` (baseline ratchet) | 12 | **12** *(sin cambio)* |

Pendiente 2.º corte (fuera de `_armar`): `_mensajes_14_dias`, `_graph_linea` / `estado_una_linea` si el archivo vuelve a crecer.

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK (0 issues) |
| `makemigrations --check --dry-run` | Drift esperado `0219_alter_plantillameta_tipo` (regla slice) |
| `python manage.py test core.tests.test_admin_home` | **13 OK** (entorno local SQLite; en CI usar PostgreSQL `eki-test-pg`) |
| `scripts/ratchet_complejidad.py --archivo core/admin/home_data.py` | `_armar` ya no supera 150 líneas |
| `ruff check --select F821` (archivos tocados) | No instalado en `eki_venv311`; correr en CI o venv con ruff |

## Fuera de alcance (respetado)

- `admin_panel.py`, `panel_snapshot`, estudiantes, portal, `bot_comercial`, `dashboard_avanzado`.

## Push

```bash
git push -u origin slice/r6-home-data-extract
```

Sin merge a `main`, sin deploy.