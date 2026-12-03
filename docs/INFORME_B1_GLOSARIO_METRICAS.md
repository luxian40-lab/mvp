# Informe B1 — Glosario canónico de métricas (copy + definiciones)

**Corte:** B1 del plan estabilización § Admin + analítica  
**Fecha:** 3 de diciembre de 2026  
**Rama:** `slice/admin-b1-glosario` @ `origin/main` (`f5c43184`)  
**Worktree:** `eki_wt/slice_b1`  
**Precedente:** `docs/INFORME_B0_ANALITICA_INVENTARIO.md`

**Gate B1:** misma cifra en portal y en corte ops **cuando el nombre coincide**; etiquetas que no diluyan con 0 % ni confundan denominadores. Este slice **no** cambia fórmulas ni índices (B2).

---

## 1. Cinco cifras canónicas

Cada fila es la definición **honesta** que Data fija para producto y ops. El denominador es obligatorio en UI o tooltip.

### 1.1 Inscritos

| Campo | Valor |
|-------|--------|
| **Qué cuenta** | Filas `ProgresoEstudiante` en el filtro (curso, grupo, fechas, org). Una persona puede aportar varias filas. |
| **Denominador** | N/A (conteo absoluto). |
| **No confundir con** | **Registrados** = personas en cohorte `estudiantes_analitica(org)` (P-U01, A-R01). |
| **IDs B0** | P-C01, P-CE04, A-E01, A-R10 hint «inscripciones». |
| **Fuentes** | `portal/metricas_curso.py`, `portal/retencion_service`, `embudo_learning`. |

### 1.2 En curso (dos variantes vigentes — B1 solo etiqueta)

| Variante | Definición | Denominador | IDs B0 | Fuente |
|----------|------------|-------------|--------|--------|
| **En curso (avance real)** | Personas con inscripción no terminada y avance real (`fecha_ultimo_avance` o módulo cerrado con regla `_ids_en_curso`). | Personas en universo analítica | P-U02, A-R02, P-H03 *distinto* | `portal/uso_plataforma._ids_en_curso` |
| **En curso (≥1 módulo)** | Inscripciones `completado=False` y `n_mods > 0`. No exige `fecha_ultimo_avance`. | Inscripciones del scope (informe / hero) | P-H03, P-M08, A-ME08 | `dashboard_ops.resumen_dashboard_rapido`, `calcular_metricas_empresa` |

**B1 — etiquetas renombradas**

- Portal Analítica › Uso y Admin Reportes B2B: **En curso (avance real)**.
- Portal inicio, Métricas detalladas y admin Métricas por empresa (JS): **En curso (≥1 módulo)**.

**B2 (pendiente):** unificar fórmula o documentar una sola North Star por superficie.

### 1.3 Culminación (siempre con denominador en el nombre)

| Métrica UI | Numerador | Denominador | IDs B0 |
|------------|-----------|-------------|--------|
| Culminación sobre iniciadores | Terminaron (inscripción completada) | Quienes iniciaron (avance real) | P-U05, P-C03, A-P03, A-R10 |
| Culminación sobre aceptantes | Registrados que completaron ≥1 curso | Registrados cohorte | P-U06, P-C04, A-R05 «Finalización» |
| Completación (Pulso / métricas empresa) | Inscripciones `completado=True` | Total inscripciones del filtro | A-X02, P-M02, P-M07 |

**Regla copy:** no usar solo «Culminación» o «Finalización» sin «sobre …» o «completación inscripciones».

### 1.4 NPS

| Campo | Valor |
|-------|--------|
| **Fórmula** | % promotores (notas 9–10) − % detractores (1–6) sobre notas 1–10 al cierre. Pasivos 7–8 en base, fuera del cálculo. |
| **Denominador** | Todas las notas de cierre en el scope (org, filtro pulso, curso según pantalla). |
| **IDs B0** | P-N01…04, A-P05, A-X04 |
| **Fuente** | `core/analitica/nps_cierre.nps_nota_cierre` |
| **Ops** | Contrato `ops_contrato.METRICAS_OPS['nps']` — mismo texto que portal. |

### 1.5 Activos (ventana obligatoria en etiqueta)

| Etiqueta canónica B1 | Universo | Ventana / actividad | IDs B0 |
|---------------------|----------|---------------------|--------|
| **Activos 7 días · NS** | `estudiantes_analitica(org)` | Avance o WA INCOMING últimos 7 días | A-P01, A-G01, contrato ops |
| **Activos este mes** | En curso (avance real) | Avance o INCOMING en mes calendario actual | P-U09, A-R06 |
| **Activos 30 días** | Estudiantes del scope informe | Avance o INCOMING en 30 días | P-M10, A-ME10 |
| **Activos · N d** (retención) | Filtro CE | `dias_activo` del filtro (p. ej. 7) | P-CE03 banda, A-CE03 |
| **Activos por mes** (serie) | Registrados / cohorte mes | Conteo mensual en gráfico — no es NS 7d | P-U chart, A-R chart |

**North Star ops:** `activos_7d` (`ops_contrato`, `portal/ops_analitica`).

---

## 2. Etiquetas engañosas — renombre B1 (solo copy)

| Antes | Después | Motivo | IDs |
|-------|---------|--------|-----|
| Abandono (admin Reportes) | **Tasa de no inicio** | `abandono_pct` = registrados sin avance; portal ya decía P-U07 | A-R04 |
| Abandonos (gráfico mes) | **Sin avance por mes** | Cohorte registrada en el mes sin avance; ≠ abandono 2 semanas | P-U chart, A-R chart |
| Activos (gráfico mes) | **Activos por mes** | Serie mensual, no 7d ni 30d | P-U, A-R |
| Activos (retención admin) | **Activos · N d** | Ventana en etiqueta | A-CE strip retención |
| En curso (genérico) | Ver §1.2 | Dos fórmulas distintas | P-H03, P-U02, P-M08, A-R02 |

**Sin cambio de valor:** Admin «Abandono 2 semanas» en Portfolio (A-P04) sigue alineado con P-U08 y `abandono_2s_pct`.

---

## 3. Paridad portal ↔ ops (mismos nombres, misma fuente)

| Clave contrato | Label UI | Portal | Admin |
|----------------|----------|--------|-------|
| `activos_7d` | Activos 7 días | Export / ops (si aplica) | Portfolio, Glance |
| `inicio_pct` | Tasa de inicio | P-U04, cursos | A-P02 |
| `culminacion_iniciados_pct` | Culminación sobre iniciadores | P-U05 | A-P03 |
| `abandono_2s_pct` | Abandono 2 semanas | P-U08 | A-P04 |
| `nps` | NPS | P-N01 | A-P05 |

Reportes B2B admin reutiliza `programa_uso` del portal; tras B1, **Tasa de no inicio** en admin coincide con P-U07.

---

## 4. Qué queda para B2

- Unificar **En curso** (avance real vs `n_mods`) o segregar dashboards.
- Revisar **Completación** Pulso vs **Culminación sobre aceptantes** (misma cifra solo con filtros equivalentes).
- Índices / performance en tablas grandes.
- Certificados con filtro de fechas en Pulso vs uso.

---

## 5. Gate B1

- [x] Glosario canónico con denominador explícito e IDs B0.
- [x] Etiquetas P0 renombradas (Abandono, En curso, Activos).
- [x] Sin cambio de fórmulas.
- [ ] B2: alinear números donde aún divergen con distinto cómputo.

**Criterio de listo:** coordinador y ops leen el mismo nombre en portal Reportes y admin Reportes; gráficos no dicen solo «Activos» ni «Abandonos» sin contexto.