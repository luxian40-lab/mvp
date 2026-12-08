# Informe P7 — índices restantes, volumen de prueba y retención de logs

Rama: `slice/p7-indices` (base `e93a9b30`). Migración `0220` depende de `0218` (no de `0219_alter_plantillameta_tipo`, drift en otra rama).

## Ya existía en esta rama (no rehecho)

| Pieza | Ubicación |
|-------|-----------|
| `ResumenDiarioCurso` + backfill | `core/analitica/`, `backfill_resumen_diario`, `verificar_resumen` |
| Índices `core_wlog_est_ag_fec_idx`, `core_evap_est_tip_crt_idx` | migración `0216_whatsapplog_evap_idx_concurrent.py` |
| `UsoLLM` índice `(cliente, creado)` | modelo / migración histórica `0163_usollm` |
| `WhatsappLog.mensaje_id` con `db_index=True` | modelo desde migración inicial |

## Índices nuevos (0220, `atomic = False`, `AddIndexConcurrentlySiPostgres`)

| Tabla | Campos | Nombre |
|-------|--------|--------|
| `WhatsappLog` | `canal`, `tipo`, `fecha` | `core_wlog_canal_tipo_fec` |
| `EnvioCampanaMeta` | `campana`, `estado` | `core_envmeta_camp_est` |

El `UniqueConstraint(campana, estudiante)` en envíos Meta se mantiene; el índice compuesto es adicional para listados por estado.

## Lectura de `ResumenDiarioCurso` en portal

`portal/retencion_service.py` agrega KPIs vía `_kpis_agregados_resumen_diario` → `core.analitica.resumen_diario_lectura.obtener_kpis_curso` cuando `EKI_RESUMEN_DIARIO_ENABLED` y filtros simples (curso sin grupo ni rango de fechas). El panel admin usa el mismo módulo de lectura (`core/tests_resumen_diario_lectura.py`).

## Comando `generar_datos_volumen`

- Rechaza si `DATABASES['default']['NAME']` no contiene `test` o si `HOST` no es `localhost` / `127.0.0.1`.
- Flags `--logs` y `--eventos`, tope **5000** cada uno (implementación acotada para EXPLAIN local).
- Uso: `python manage.py generar_datos_volumen --logs 800 --eventos 0 --settings=mvp_project.settings_test`

## EXPLAIN (consultas representativas)

Tras semilla (~800–5000 logs) y `ANALYZE core_whatsapplog`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM core_whatsapplog
WHERE canal = 'meta' AND tipo = 'INCOMING' AND fecha >= NOW() - INTERVAL '30 days';
```

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM core_enviocampanameta
WHERE campana_id = :campana_id AND estado = 'PENDIENTE';
```

**Corrida del 7 de diciembre de 2026** en `eki-test-pg` (`localhost:5433`), después de `0220` y `ANALYZE`, con 800 `WhatsappLog` (`canal=meta`, `tipo=INCOMING`) y `core_enviocampanameta` vacía.

Los dos índices existen: `core_wlog_canal_tipo_fec` y `core_envmeta_camp_est`.

Las dos consultas salieron **Seq Scan** (costo ~35 en logs, ~0 en envíos). A este tamaño Postgres no usa el índice. Se dejan: el plan los pide para volumen real y el seq scan de 800 filas no demuestra que sobren.

## Retención de texto en `WhatsappLog`

| Setting | Default | Efecto |
|---------|---------|--------|
| `LOG_RETENCION_DIAS` | `0` | Apagado: comportamiento actual sin borrado/anonymización automática. |

Comando `anonimizar_logs_viejos`: con `LOG_RETENCION_DIAS=0` no toca filas; con `N>0` pone `mensaje=''` en registros con `fecha` anterior a `N` días, conservando `telefono`, `tipo`, `estado`, `fecha`. **No** enganchado al beat de Celery.

## Commits de este hueco

1. `perf(analitica): índices P7 WhatsappLog y EnvioCampanaMeta`
2. `feat(ops): comando generar_datos_volumen para EXPLAIN local`
3. `feat(retencion-datos): LOG_RETENCION_DIAS y anonimizar_logs_viejos`