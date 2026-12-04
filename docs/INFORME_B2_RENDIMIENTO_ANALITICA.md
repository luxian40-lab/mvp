# Informe B2 — Rendimiento analítica (N+1 avance + paridad En curso)

**Corte:** B2 del plan estabilización § Admin + analítica  
**Fecha:** 3 de diciembre de 2026  
**Rama:** `slice/admin-b2-rendimiento` @ `origin/main`  
**Worktree:** `eki_wt/slice_b2`  
**Precedente:** `docs/INFORME_B1_GLOSARIO_METRICAS.md`

---

## 1. Hot paths tocados

| Superficie | Archivo | Antes | Después |
|------------|---------|-------|---------|
| Detalle estudiante portal | `portal/views.py` | `p.porcentaje_avance()` por inscripción | `mapa_porcentaje_avance(ids)` (consultas fijas) |
| Export reenganche | `portal/exports.py` | Idem en bucle queryset | Mapa batch antes del bucle |
| Excel métricas admin | `core/analitica/dashboard_avanzado.py` | `prog.porcentaje_avance()` por estudiante | Mapa sobre `progresos_lista` |
| Distribución por módulo (Pulso) | `core/analitica/metricas_empresa.py` | `modulos_completados.count()` en bucle | `annotate(mods_comp=Count(...))` |
| Contrato ops | `core/analitica/ops_contrato.py` | Abandono 2s sin denominador explícito | `denominador: en_curso_avance_real` + claves B1 |

**Fuera de alcance B2 (conversación WA):** `continuar_leccion`, intents, PQRS siguen llamando `porcentaje_avance()` instancia.

---

## 2. Módulo batch

`core/analitica/avance_progreso.py` — `mapa_porcentaje_avance(progreso_ids)`:

- Misma regla que `ProgresoEstudiante.porcentaje_avance`: denominador = módulos publicados WA (o todos si `modo_aula=clases`).
- Consultas: progresos `only`, módulos por curso, `ModuloCompletado` filtrado por ids.
- Sin migración ni campo cacheado nuevo.

---

## 3. En curso — dos variantes (B1 labels, B2 paridad números)

| Clave contrato | Label | Cómputo |
|----------------|-------|---------|
| `en_curso_avance_real` | En curso (avance real) | `portal.uso_plataforma.ids_en_curso_avance_real` → KPI ops `glance_cliente['en_curso']`, base `abandono_2s_pct` |
| `en_curso_inscripcion_modulo` | En curso (≥1 módulo) | `metricas_empresa.calcular_metricas_empresa` → `completado=False` y `n_mods>0` |

**No se unifican en un solo número** (producto mantiene dos lecturas); sí quedan documentadas en `METRICAS_OPS` y el denominador de abandono 2s apunta a avance real.

Helpers exportados: `contar_en_curso_avance_real(org)`, `ids_en_curso_avance_real(ids, org)`.

---

## 4. Antes / después (comportamiento)

- **% avance en listados:** valores idénticos al método instancia (test `core.tests_avance_progreso_batch`).
- **Queries:** de O(n) consultas por fila a O(1) agregados por listado (n = inscripciones en pantalla).
- **EXPLAIN:** no corrido en este slice (tablas de prueba pequeñas); patrón equivalente al ya usado en `core/admin/clientes_v2.mapa_avance_por_cliente`.

---

## 5. Gate B2

- [x] Hot paths portal + dashboard excel sin `porcentaje_avance()` en bucle.
- [x] Test gate: `patch` `porcentaje_avance` → `AssertionError` en `filas_reenganche_sin_modulo`.
- [x] Paridad `en_curso` glance ops ↔ `uso_plataforma`.
- [x] Contrato ops con denominador explícito abandono 2s.

**Suites:** `core.tests_avance_progreso_batch`, `portal.tests_ops_analitica`, `portal.tests_uso_plataforma`, `portal.tests` (export).

---

## 6. Commits sugeridos (slice)

1. `feat(analitica): mapa_porcentaje_avance y listados portal/dashboard`
2. `docs(analitica): contrato en_curso y abandono 2s denominador`
3. `test(analitica): gate N+1 y paridad en_curso ops`