# Informe R6 — `core/analitica/dashboard_avanzado.py`

**Rama:** `slice/r6-dashboard-avanzado-extract`  
**Base:** `origin/main` (`0d3c01f0`)  
**Worktree:** `C:\Users\luxia\eki_wt\r6_dashboard_adv`  
**Alcance:** solo movimiento; sin cambio de fórmulas (alineado B0–B2: dominio `core/analitica/`, Excel con `mapa_porcentaje_avance` intacto).

## Extractos (movimiento puro)

| Commit | Módulo nuevo | Origen |
|--------|--------------|--------|
| `c2f87e15` | `dashboard_avanzado_excel.py` | `_avance_drip_pct`, helpers Excel, `exportar_metricas_excel` |
| `3a6562ef` | `dashboard_avanzado_scopes.py` | Filtros GET + querysets + ventanas temporales |
| `0e904ddd` | `dashboard_avanzado_metricas_clientes.py` | Bloques 1–2 (clientes / estudiantes) |
| `cef77609` | `dashboard_avanzado_metricas_mensajeria.py` | Bloque 3 mensajería + 3B GEI |
| `ffac3ea9` | `dashboard_avanzado_metricas_operaciones.py` | Bloques 4–10 (campañas … series temporales) |
| `ffac3ea9` | `dashboard_avanzado_metricas_contexto.py` | Alertas/KPIs + dict de contexto template |
| `cef77609` + `ffac3ea9` | `dashboard_avanzado.py` (fachada) | Orquestación final (aplicar `ffac3ea9` tras `cef77609`; la fachada importa módulos de operaciones/contexto) |

**Callers:** `core/urls/admin_urls.py` sigue importando `exportar_metricas_excel` desde `core.analitica.dashboard_avanzado` (re-export).

## Líneas (funciones grandes, AST)

| Función | Antes | Después |
|---------|------:|--------:|
| `dashboard_metricas` | **515** | **10** |
| `exportar_metricas_excel` | 180 (`dashboard_avanzado.py`) | **184** (`dashboard_avanzado_excel.py`) — pendiente 2.º corte por hoja |
| `dashboard_avanzado.py` (archivo) | ~798 | **43** |
| Suma módulos `dashboard_avanzado_*` | — | **1022** (headers/imports; sin duplicar lógica) |

Funciones nuevas ≤150: `metricas_dashboard_operaciones` (140), `contexto_dashboard_metricas` (108), `metricas_dashboard_mensajeria` (92), `metricas_dashboard_gei` (82), `metricas_dashboard_clientes_estudiantes` (≤90).

## Gates

| Gate | Resultado |
|------|-----------|
| `python manage.py check` | OK (0 issues), `eki_venv311` |
| `makemigrations --check --dry-run` | Drift esperado `0219_alter_plantillameta_tipo` (ignorado) |
| `scripts/ratchet_complejidad.py --archivo core/analitica/dashboard_avanzado.py --aceptar-movimiento` | OK (`dashboard_metricas` ya no monolito) |
| Freno global `--aceptar-movimiento` | `lineas_en_funciones_grandes` **baja**; `exportar_metricas_excel` sigue >150 (pre-existente). Actualizar baseline en integración. |
| `ruff check --select F821` | No instalado en `eki_venv311`; revisión manual imports OK |
| `pytest core/tests_api_lxp.py` (export Excel) | **No ejecutado:** PostgreSQL `localhost:5433` sin servicio |

**Suites sugeridas con `eki-test-pg`:** `core/tests_api_lxp.py` (export), smoke admin dashboard métricas / gerencial.

## Fuera de alcance (respetado)

`portal/`, `admin_panel`, `estudiantes`, `bot_comercial`, `home_data`, `panel_snapshot`, webhook, envío.

## Push

`git push -u origin slice/r6-dashboard-avanzado-extract` — sin merge a `main`, sin deploy.