# EXPLAIN — índices bloque 7b (P7)

Correr en **producción** (o réplica con carga similar) **antes** y **después** de aplicar `0216_whatsapplog_evap_idx_concurrent.py`. No pegar planes inventados aquí; solo plantillas.

## WhatsappLog — `core_wlog_est_ag_fec_idx`

Consulta típica (historial por estudiante y agente, reciente primero):

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, fecha, agente_usado, tipo, estado
FROM core_whatsapplog
WHERE estudiante_id = :estudiante_id
  AND agente_usado = :agente
ORDER BY fecha DESC
LIMIT 50;
```

**Antes:** anotar si aparece `Seq Scan` / `Sort` sobre muchas filas.  
**Después:** buscar uso de `Index Scan` o `Bitmap Index Scan` sobre `core_wlog_est_ag_fec_idx`.

## EstudianteEventoAprendizaje — `core_evap_est_tip_crt_idx`

(Campo temporal real: `created_at`, no `creado`.)

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tipo, created_at, modulo_id
FROM core_estudianteeventoaprendizaje
WHERE estudiante_id = :estudiante_id
  AND tipo = :tipo
ORDER BY created_at DESC
LIMIT 100;
```

**Antes / después:** mismo criterio; el índice compuesto cubre filtro por `(estudiante_id, tipo)` y orden por `created_at`.

## Aplicación

```bash
python manage.py migrate core 0216 --database=default
```

Migración `atomic = False`; en Postgres crea índices con `CONCURRENTLY` (sin bloqueo exclusivo prolongado en escrituras).