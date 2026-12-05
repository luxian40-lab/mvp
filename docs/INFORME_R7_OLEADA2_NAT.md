# Informe R7 — oleada 2b (Nat / bot comercial)

Rama: `slice/r7-oleada2-nat`  
Worktree: `C:\Users\luxia\eki_wt\r7_nat_ex`  
Base: `origin/main` (`0d3c01f0`, merge oleada 1)

## Objetivo gate

- En archivos tocados: **cero** `except Exception` y **cero** `pass` mudo en handlers.
- Fallos de envío WhatsApp: se registran (`logger.exception`); texto principal sigue levantando `RuntimeError` si Twilio devuelve `success=False` (sin tragar en silencio).
- Ratchet `excepts_amplios`: **bajar** (no subir).
- Sin cambios de routing Nat.

## Conteo ratchet global

| Métrica | Antes (main) | Después |
|---------|-------------:|--------:|
| `excepts_amplios` | 917 | **879** (−38) |

Conteo solo `core/bot_comercial/*.py` (`except Exception` / bare `except`):

| Archivo | Antes → Después |
|---------|-----------------|
| `webhook.py` | 14 → **0** |
| `consulta.py` | 7 → **0** |
| `entrada.py` | 5 → **0** |
| `salida.py` | 5 → **0** |
| `productos_media.py` | 5 → **0** |
| `vision.py` | 2 → **0** |
| **Total** | **38 → 0** |

## Cambio principal

- Hooks opcionales (eventos IA, HITL, Agrosavia, cuota, sandbox): tupla acotada + `logger.exception`.
- Fallback web: `import requests` explícito + `requests.RequestException` / JSON / settings `TypeError`/`ValueError`.
- Extracción documental / media producto: `OSError`, `ClientError`, sin `pass` mudo.
- `_call_with_timeout`: `finally` para apagar pool (sin `except Exception` de limpieza).

## Gates ejecutados

| Gate | Resultado |
|------|-----------|
| `manage.py check` | OK |
| `makemigrations --check --dry-run` | Solo drift conocido `0219` (ignorado) |
| `scripts/ratchet_complejidad.py` | `excepts_amplios` 917 → 879 |
| `core.tests_smoke_nat_celery`, `core.tests_twilio_webhook_security` | 4 tests OK (Postgres vía `DATABASE_URL`; módulo `tests_nati` sin casos descubiertos en este entorno) |

## Commits (uno por archivo)

Ver `git log origin/main..HEAD` en la rama.

## Fuera de scope (oleada 2b)

- `core/agentes/*` fuera de `bot_comercial`
- Admin, portal, certificados (oleada 1)