# Informe R7 — oleada 1 (envío / cobro LLM / certificados)

Rama: `slice/r7-oleada1-envio-llm-cert`  
Worktree: `C:\Users\luxia\eki_wt\r7_oleada1`  
Base: `origin/main` (`f55bfe84`)

## Objetivo gate

- En archivos tocados: **cero** `except Exception: pass`.
- Ratchet `excepts_amplios`: **no subir** en la oleada.

## Conteo ratchet global

| Métrica | Antes | Después |
|---------|------:|--------:|
| `excepts_amplios` | 934 | **917** (−17) |

## Archivos tocados (ownership oleada 1)

| Archivo | `except Exception` (antes → después) | Cambio principal |
|---------|--------------------------------------|------------------|
| `core/canal/envios.py` | 15 → 14 | JSON Graph: `ValueError`; log en fallo de request |
| `core/agentes/presupuesto_llm.py` | 2 → 0 | `RedisError` + errores de red; ya había `logger.exception` |
| `core/certificados/certificado_service.py` | 24 → 21 | S3 `ClientError`; logs en fallbacks URL/UI |
| `core/certificados/certificado_presencial_service.py` | 5 → 5 | `logger.exception` en lotes presenciales |
| `core/certificados/generador_certificados.py` | 14 → 5 | Fuentes/colores: `OSError` / `ValueError` |
| `core/certificados/models_certificados.py` | — | Log en sync URL plantilla |
| `core/certificados/certificado_artefacto.py` | 1 → 0 | `_setting_int`: `TypeError` / `ValueError` |

No se tocó: `admin_panel`, `campana_meta`, `plantilla_meta*`, portal.

## Gates ejecutados

| Gate | Resultado |
|------|-----------|
| `manage.py check` | OK |
| `makemigrations --check --dry-run` | Solo drift conocido `0219` (ignorado) |
| `scripts/ratchet_complejidad.py` | `excepts_amplios` 934 → 917 |
| Tests `tests_presupuesto_llm`, `tests_envio_certificados`, `tests_certificado_*` | **No ejecutados**: Postgres `localhost:5433` rechazado; Docker Desktop apagado |

## Commits (uno por archivo / tema)

Ver `git log origin/main..HEAD` en la rama.

## Oleada 2 (fuera de este slice)

- `core/views/admin_panel.py`, `dashboard_unificado`, `panel_snapshot`
- `campana_meta`, `campanas`, plantillas Meta admin
- Bot comercial Nat (`core/agentes/…` fuera de presupuesto)
- `core/canal/twilio_media.py`, `meta_waba.py`, `sandbox_canal.py` (muchos `except Exception` con degradación válida — revisar con R3/R6)