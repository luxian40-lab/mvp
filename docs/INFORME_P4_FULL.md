# INFORME P4-full

BLOQUE: P4-full (sección 8, `docs/PLAN_P4_A_P8_EKI.md`)

## Qué ya estaba en la rama

- Interfaz `Sender` (`core/lineas/sender.py`: `MetaSender` / `TwilioSender`, `sender_de_linea`).
- Reenganche drip 08:00 sobre `core/campanas/reenganche_meta.py`, tarea `core.tasks.reenganche_drip_content_diario`, flag `META_REENGANCHE_ENABLED` (default `false`).
- Campañas Meta v2: claim, pausa por línea (`core/campanas/campana_meta_ritmo.pausar_campanas_por_linea`), beat `enviar-campanas-meta-programadas`.
- `WHATSAPP_GRAPH_BASE_URL` y versión Graph en settings (`WHATSAPP_API_VERSION`, default **v19.0** — no modificada en este slice).

## Qué agrega este slice

| Pieza | Módulos nuevos / tocados |
| --- | --- |
| Calidad / tier del número | `core/canal/models_p4_wa.NumeroWAEstado`, `core/canal/numero_wa_sync`, `core/tasks.sincronizar_numero_wa_estado`, beat horario |
| Media `media_id` | `core/canal/models_p4_wa.MediaWA`, `core/canal/media_wa`, hook en `core/lineas/envio.enviar_meta` |
| Reenganche inactivos | `core/campanas/reenganche_inactivos`, `core.tasks.reenganche_inactivos_diario`, beat 09:00 |
| A/B plantilla inactivos | `plantilla_reenganche()` en el mismo módulo |
| Carga sintética | `core/carga/sintetica`, comando `crear_org_prueba_carga`, bloqueo en `MetaSender` / `TwilioSender` |

Migración: `0219_p4_numero_wa_media` (expand; reversible).

## Flags y default (producción sin cambio)

| Variable | Default |
| --- | --- |
| `EKI_NUMERO_WA_ESTADO_ENABLED` | `false` |
| `EKI_PAUSA_CAMPANA_CALIDAD_ROJA` | `false` |
| `EKI_MEDIA_ID_ENABLED` | `false` |
| `REENGANCHE_INACTIVOS_ENABLED` | `false` |
| `REENGANCHE_AB_ENABLED` | `false` |
| `EKI_ENTORNO_CARGA` | vacío (no `1`) |
| `DIAS_INACTIVIDAD_REENGANCHE` | `7` (ya estaba en settings; el código usa 14 solo si el setting no existe) |
| `WA_PROACTIVO_MAX_SEMANA` | `3` |
| `WA_HORARIO_SILENCIO` | `20:00-07:00` |
| `META_TEMPLATE_INACTIVOS_REENGANCHE` / `_A` / `_B` | vacío |

## Tests (área)

```
python manage.py test core.tests_numero_wa_estado core.tests_media_wa \
  core.tests_reenganche_inactivos core.tests_carga_sintetica \
  --settings=mvp_project.settings_test --noinput
```

Resultado local: **13 OK** (Postgres `localhost:5433`, contenedor `eki-test-pg`, 7 de diciembre de 2026). La tarea queda reexportada en `core.tasks.reenganche_inactivos_diario` y en el beat a las 09:00; con el flag apagado no envía.

## Gates

- `python manage.py check`: OK.
- `makemigrations --check --dry-run`: drift conocido `0220_alter_plantillameta_tipo` (no creado).

## Inventario Twilio (grep `twilio|Twilio` en `core/*.py`)

Siguen importando o nombrando Twilio, entre otros: `core/canal/envios.py`, `core/canal/whatsapp_service.py`, `core/canal/twilio_*`, `core/views/webhook_twilio.py`, `core/views/twilio_transporte.py`, `core/lineas/sender.TwilioSender`, campañas legacy `Campana` / `TWILIO_TEMPLATE_*`, y ~270 archivos más en `core/` (tests incluidos). **No se retira Twilio en este slice.**

## [MANUAL]

- Activar flags solo en entorno de ensayo.
- `EKI_ENTORNO_CARGA=1` solo en el entorno de carga sintética.
- Verificar calidad real del número en Meta antes de `EKI_PAUSA_CAMPANA_CALIDAD_ROJA=true`.