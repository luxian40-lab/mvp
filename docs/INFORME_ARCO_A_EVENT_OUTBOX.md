# Informe Arco A — EventOutbox (contrato usable)

Fecha: 2026-12-05  
Rama: `slice/arco-a-event-outbox-contrato`

## Qué se entregó

- Helper `core.analitica.hecho_outbox.emitir_hecho_outbox`: normaliza `event_type`, rellena `territory_id` vía `resolver_territory_id` si falta, fija `pii_class`, e idempotencia opcional (`uuid5` por `event_type:idempotency_key`).
- `publicar_evento` acepta `event_id` opcional (sin cambiar el default `uuid4`).
- Callers migrados (envoltorio, mismo comportamiento de escritura):
  1. `core.analitica.telemetria` → `emitir_hecho_outbox` con `idempotency_key=telemetria:{pk}`.
  2. `registrar_senal_territorial` (emisión `reporte.*`) → `emitir_hecho_outbox` con `idempotency_key=senal:{pk}`.

## Fuera de alcance (respetado)

- Event Engine nuevo, Data Lake / ElastiCache, `EKI_IQ_RURAL_AGREGADOS_ENABLED`, backfill masivo.

## Gates

- `manage.py check`
- Tests: `core.tests_hecho_outbox_arco_a` (+ territorio Arco A ya en main)

## Cobertura de medición

Idempotencia y territory_id se validan en fixture/test; no hay job de backfill de histórico.
