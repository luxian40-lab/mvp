# Informe R6 — `core/admin/campanas.py`

Frente R6 del plan de estabilización modular y decisión A4 (`docs/INFORME_A4_ADMIN_MENSAJERIA.md`).

## Resumen

| Métrica | Valor |
| --- | --- |
| Rama | `slice/r6-campanas-extract` |
| Base | `origin/main` (`fc036905`) |
| `campanas.py` antes | **1009** líneas |
| `campanas.py` después | **573** líneas |
| Comportamiento | Sin cambio (solo movimiento + re-exports en `campanas.py`) |

## Archivos nuevos

| Archivo | Contenido extraído |
| --- | --- |
| `core/admin/whatsapplog_admin.py` | `WhatsappLogHoyFilter`, `CodigoTwilioWhatsappFilter`, `WhatsappLogAdmin` |
| `core/admin/enviolog_admin.py` | `EnvioLogAdmin` |
| `core/admin/media_paquete_admin.py` | `MediaPaqueteEntregaAdmin` |

## Registro

Patrón R6 cursos: `@admin.register` en cada módulo nuevo; al final de `campanas.py` imports `# noqa: F401` (incluye re-export de filtros WhatsappLog para tests que importan desde `core.admin.campanas`).

No se tocó: `plantilla_meta_admin.py`, `admin_panel.py`, webhook, envío Meta/Twilio.

## Commits (uno por extracto)

| Hash | Mensaje |
| --- | --- |
| `e0be8e32` | refactor(admin): extraer WhatsappLog admin a whatsapplog_admin.py (R6). |
| `716dfe70` | refactor(admin): extraer EnvioLog admin a enviolog_admin.py (R6). |
| `b6642543` | refactor(admin): extraer MediaPaqueteEntrega admin a media_paquete_admin.py (R6). |

## Gates (por commit)

| Gate | Resultado |
| --- | --- |
| `python manage.py check` | OK (0 issues) |
| `makemigrations --check --dry-run` | Drift conocido `0219_alter_plantillameta_tipo` (ignorado) |
| Tests área | `core.tests_whatsapp_fallos_admin`, `core.tests_admin_mejoras_onda3.AdminOnda3Tests.test_whatsapplog_chat_link_y_filtro_hoy`, `core.tests_unfold_admin_smoke.test_whatsapplog_changelist_ok`, `core.tests_analytics_estados` — OK |
| `git status` | Sin untracked del extracto |

## Pendiente en `campanas.py` (no bloqueante R6)

Siguen en el archivo principal: `CampanaAdmin`, `MensajePushAdmin`, `EnvioMensajePushAdmin`, `EnlaceFormularioExternoAdmin`, `RegistroFormularioExternoAdmin`, y `admin.site.site_header`.