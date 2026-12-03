# Informe B0 — Inventario analítica (portal + Admin Medir)

**Corte:** B0 del plan estabilización § Admin + analítica  
**Fecha:** 2 de diciembre de 2026  
**Rama:** `slice/admin-b0-analitica` @ `origin/main` (`f3d14a4c`)  
**Worktree:** `eki_wt/slice_b0`  
**Gate B0:** documentar qué mide cada caja visible en una frase.

**Fuentes revisadas (solo lectura):** `portal/uso_plataforma.py`, `portal/metricas_curso.py`, `portal/retencion_service.py`, `portal/ops_analitica.py`, `portal/dashboard_ops.py`, `core/analitica/ops_contrato.py`, `core/analitica/metricas_empresa.py`, `core/admin_vistas/dashboard_unificado.py`, `core/admin_vistas/panel_snapshot.py`, `core/views/admin_panel.py`, plantillas bajo `portal/templates/portal/` y `core/templates/admin/`.

**Fuera de alcance de B0:** rediseño UX, cambio de queries, índices, deploy, merge a `main`.

---

## 1. Cómo leer la tabla

| Columna | Significado |
|--------|-------------|
| **ID** | Clave estable para B1/B2 (no implica API). |
| **Cliente×línea** | **sí** = desglose o filtro por `LineaWhatsapp` en UI; **parcial** = por curso/org con línea implícita; **no** = agregado org o global. |
| **Dueño** | Quién interpreta la cifra en producto: **Cliente portal** (coordinador B2B), **Ops** (eki operaciones), **Data** (definición/glosario). |

**Universo portal (repite en muchas cajas):** cohorte `estudiantes_analitica(org)` — estudiantes activos de la org sin teléfonos de prueba/hook (`portal/analitica_universo.py`). Admin Portfolio/Glance y pestaña Reportes B2B reutilizan las mismas fórmulas donde el nombre coincide (`core/analitica/ops_contrato.py`).

---

## 2. Tabla de cajas

### 2.1 Portal — Inicio (`/portal/`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-H01 | Cursos activos | Cantidad de cursos `activo=True` de la organización. | `Curso` filtrado por `cliente=org` en `portal/views.py` → `dashboard.html` | no | Cliente portal |
| P-H02 | Participantes | Estudiantes activos (`activo=True`) del cliente. | `Estudiante` por `cliente_id` | no | Cliente portal |
| P-H03 | En curso (hero) | Inscripciones con al menos un módulo cerrado y curso no completado. | `portal/dashboard_ops.resumen_dashboard_rapido` → `ProgresoEstudiante` | no | Cliente portal |
| P-H04 | Finalizados (hero) | Inscripciones con `completado=True`. | Idem `resumen_dashboard_rapido` | no | Cliente portal |

### 2.2 Portal — Analítica › Uso (`/portal/analitica/` sección uso)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-U01 | Registrados | Personas en universo analítica de la org. | `portal/uso_plataforma.uso_plataforma` | no | Data |
| P-U02 | En curso | Personas con inscripción no terminada y avance real (fecha de avance o módulo cerrado). | `uso_plataforma._ids_en_curso` | parcial | Data |
| P-U03 | Certificados | Diplomas emitidos no anulados del universo. | `Certificado` + `ids_universo` | no | Cliente portal |
| P-U04 | Tasa de inicio | % registrados que iniciaron al menos un curso (avance real). | `metricas_cursos` totales org | parcial | Data |
| P-U05 | Culminación sobre iniciadores | % que terminaron entre quienes iniciaron. | `metricas_cursos` totales | parcial | Data |
| P-U06 | Culminación sobre aceptantes | % registrados que completaron al menos un curso. | `metricas_cursos` totales | parcial | Data |
| P-U07 | Tasa de no inicio | % registrados sin `fecha_ultimo_avance` en ningún curso. | `uso_plataforma` (`no_inicio_*`) | no | Data |
| P-U08 | Tasa de abandono 2 semanas | % de «en curso» sin avance ni WA entrante en 14 días. | `uso_plataforma` (`abandono_2s_*`) | no | Data |
| P-U09 | Activos este mes | Personas en curso con actividad (avance o INCOMING) en el mes calendario actual. | `uso_plataforma.activos_mes` | no | Ops |
| P-U10 | Tasa de retorno | % de cohorte histórica en curso que volvió tras >30 días sin actividad. | `uso_plataforma.retorno_*` | no | Data |
| P-U11 | Uso del producto | % registrados con actividad este mes. | `uso_plataforma.uso_*` | no | Ops |

### 2.3 Portal — Analítica › Retención / Centro de Éxito (`/portal/analitica/?…retencion`, `/portal/retencion/`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-CE01 | Riesgo alto | Personas con score de abandono en banda alta (contactar hoy). | `portal/retencion_service` + `centro_exito` scoring | parcial | Ops |
| P-CE02 | Riesgo medio | Banda media de riesgo de abandono. | Idem | parcial | Ops |
| P-CE03 | En buen ritmo | Banda baja; muestra activos y % del universo filtrado. | Idem | parcial | Ops |
| P-CE04 | Inscritos (strip) | Inscripciones en el filtro curso/grupo/fechas. | `_embudo_metricas_inscripcion` / resumen diario | parcial | Data |
| P-CE05 | Certificados (strip) | Certificados emitidos sobre inscritos del filtro. | `retencion_service` KPIs | parcial | Cliente portal |
| P-CE06 | Prob. terminar (est.) | Promedio de probabilidad estimada de culminar (modelo heurístico CE). | `centro_exito` / datos riesgo | parcial | Ops |

### 2.4 Portal — NPS (`/portal/analitica/nps/`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-N01 | NPS (cabecera) | % promotores (9–10) menos % detractores (1–6) sobre notas de cierre. | `core/analitica/nps_cierre.nps_nota_cierre` | parcial | Data |
| P-N02 | Promotores | Conteo notas 9–10. | Desglose NPS org | parcial | Data |
| P-N03 | Pasivos | Conteo notas 7–8. | Idem | parcial | Data |
| P-N04 | Detractores | Conteo notas 1–6. | Idem | parcial | Data |

### 2.5 Portal — Métricas por curso (`/portal/analitica/cursos/`, inscritos por curso)

Cada fila de curso expone las mismas columnas (no son cajas sueltas; una fila = un curso).

| ID | Nombre UI (columna) | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|---------------------|----------------------|--------|---------------|-------|
| P-C01 | Inscritos | Filas `ProgresoEstudiante` del curso en universo analítica. | `portal/metricas_curso.metricas_cursos` | **sí** (tabla agrupada por línea WA) | Data |
| P-C02 | Tasa de inicio | Iniciaron con avance real / inscritos del curso. | Idem | sí | Data |
| P-C03 | Culminación sobre iniciadores | Terminaron / iniciaron del curso. | Idem | sí | Data |
| P-C04 | Culminación sobre aceptantes | Terminaron / inscritos del curso. | Idem | sí | Data |
| P-C05 | Avance promedio | Promedio % avance sobre módulos publicados WA. | Idem (`avance_pct`) | sí | Data |

Detalle inscritos (`/portal/analitica/cursos/<id>/inscritos/`): lista por persona (estado avance); sin cajas KPI adicionales.

### 2.6 Portal — Métricas detalladas (`/portal/metricas/`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-M01 | Estudiantes activos | Estudiantes `activo=True` del cliente (scope informe). | `calcular_metricas_empresa` | no | Cliente portal |
| P-M02 | Tasa completación | % inscripciones completadas sobre total inscripciones. | Idem `tasa_completacion` | no | Data |
| P-M03 | Certificados emitidos | Certificados emitidos del scope. | Idem | no | Cliente portal |
| P-M04 | Cursos activos | Cursos activos del cliente. | Idem | no | Cliente portal |
| P-M05 | Mensajes WhatsApp | Logs WA del scope estudiantes. | `WhatsappLog` scoped | no | Ops |
| P-M06 | Puntos promedio | Media `puntos_totales` gamificación. | `PerfilGamificacion` | no | Ops |
| P-M07 | Finalizados / totales | Ratio inscripciones completadas vs inscritas. | Resumen educativo | no | Data |
| P-M08 | En curso | Inscripciones no completadas con `n_mods > 0`. | `calcular_metricas_empresa` | no | Data |
| P-M09 | No iniciados | Inscripciones no completadas con cero módulos cerrados. | Idem | no | Data |
| P-M10 | Activos 30 días | Estudiantes con avance o mensaje entrante en 30 días. | Idem `activos_ultimos_30_dias` | no | Ops |
| P-M11 | Anillo Finalización % | % finalizados sobre inscritos (visual). | Porcentajes educativos | no | Cliente portal |
| P-M12–15 | Semáforos (4) | Meta vs real para finalización, inicio, no iniciados, lectura. | `calcular_semaforo` + metas org | no | Cliente portal |
| P-M16–19 | Metas (4) | Umbrales configurados (finalización, inicio, máx. no iniciados, lectura). | `MetaMetricaEmpresa` / defaults | no | Cliente portal |
| P-M20–23 | WA detalle (4) | Entregados, leídos, audios, interacciones IA en scope. | Vista ejecutiva portal | no | Ops |

### 2.7 Portal — Cobertura (`/portal/cobertura/`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| P-G01 | Participantes | Estudiantes activos org con datos de ubicación agregados. | `portal/cobertura_geo` / resumen | no | Cliente portal |
| P-G02 | Departamentos | Departamentos distintos en la cohorte. | Idem | no | Cliente portal |
| P-G03 | Municipios | Municipios distintos reportados. | Idem | no | Cliente portal |
| P-G04 | En mapa DANE | Participantes geocodificables en capa DANE. | Idem | no | Data |

---

### 2.8 Admin Medir — Portfolio (`/admin/dashboard/` tab `portfolio`, sin `cliente`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-P01 | Activos 7 días · NS | Personas con avance o WA INCOMING en 7 días (universo analítica por org). | `portal/ops_analitica.activos_7d` | no (tabla multi-org) | Data |
| A-P02 | Tasa de inicio | Inicio real / registrados por org. | `metricas_cursos` + contrato ops | no | Data |
| A-P03 | Culminación sobre iniciadores | Terminaron / iniciaron por org. | Idem | no | Data |
| A-P04 | Abandono 2 semanas | En curso sin actividad 14d / en curso. | `uso_plataforma` | no | Data |
| A-P05 | NPS | NPS notas cierre por org. | `nps_nota_cierre` | no | Data |
| A-P06 | Señal (semáforo) | Heurística ops (combinación inicio/culminación/abandono/NPS). | `ops_analitica._semaforo` | no | Ops |

### 2.9 Admin Medir — Glance org (`/admin/dashboard/?tab=portfolio&cliente=<id>`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-G01–05 | Mismas 5 cajas Portfolio | Igual que A-P01…A-P05 para una org. | `glance_cliente` | no | Data / Ops |

### 2.10 Admin Medir — Pulso / Executive (`?tab=executive`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-X01 | Estudiantes | Estudiantes activos en el filtro GET (org/curso/grupo/fechas). | `dashboard_unificado` queryset `estudiantes_q` | parcial | Ops |
| A-X02 | Completación | `progreso completado / total progreso` del filtro (%). | `cursos_completados / total_inscripciones` | parcial | Data |
| A-X03 | Certificados | Certificados emitidos en el filtro. | `Certificado` scoped | parcial | Cliente portal |
| A-X04 | NPS | NPS del filtro (notas cierre). | `_charts_y_nps_pulso` | parcial | Data |
| A-X05 | Organizaciones | Clientes contados según filtro. | `dashboard_unificado` | no | Ops |
| A-X06 | Leads B2B | Prospectos capturados en rango de fechas del filtro. | `ProspectoB2B` | no | Ops |
| A-X07 | Cursos (catálogo) | Conteo cursos según alcance del filtro. | `dashboard_unificado.total_cursos` | no | Ops |

### 2.11 Admin Medir — Cursos y avance › Reportes B2B (`?tab=learning&section=reportes&cliente=`)

Réplica admin del bloque uso portal (+ extensiones). Fuente principal: `uso_plataforma` + `metricas_cursos` vía `programa_uso` / `programa_cursos` en `admin_panel`.

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-R01 | Registrados | Universo analítica org. | `programa_uso` | no | Data |
| A-R02 | En curso | Idem P-U02. | `uso_plataforma` | no | Data |
| A-R03 | Certificados | Idem P-U03. | Idem | no | Cliente portal |
| A-R04 | Abandono | **Etiqueta legacy:** % registrados sin avance (`abandono_pct` alias de no inicio). | `uso_plataforma` | no | Data |
| A-R05 | Finalización | % registrados que completaron al menos un curso. | Derivado en capa admin | no | Data |
| A-R06 | Activos (mes) | Idem P-U09. | `uso_plataforma` | no | Ops |
| A-R07 | Respuesta | Tiempo medio respuesta WA entrante→salida 30d. | Capa programa admin | no | Ops |
| A-R08 | Uso | Idem P-U11. | `uso_plataforma` | no | Ops |
| A-R09 | Inicio cursos | Tasa inicio agregada cursos org. | `programa_cursos.total` | parcial | Data |
| A-R10 | Culminación | Culminación sobre iniciadores agregada. | Idem | parcial | Data |
| A-R11 | Avance prom. | % avance promedio inscripciones. | Idem | parcial | Data |

### 2.12 Admin Medir — Cursos y avance › Métricas por Empresa (`section=metricas_empresa`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-ME01–10 | Paridad P-M01…P-M10 | Mismas definiciones que portal métricas detalladas, con filtros admin GET. | `calcular_metricas_empresa` + `dashboard_unificado` | parcial | Data / Cliente portal |

### 2.13 Admin Medir — Embudo por módulo (`section=embudo`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-E01 | Inscritos | Inscripciones en el filtro. | `embudo_learning` | parcial | Data |
| A-E02 | Sin iniciar | Inscripciones sin avance real en embudo. | Idem | parcial | Data |
| A-E03 | Completaron | Inscripciones completadas en embudo. | Idem | parcial | Data |

### 2.14 Admin Medir — Reportes › bloque WhatsApp (misma pestaña learning/reportes con filtros)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-W01 | Total Mensajes | Conteo logs WA filtrados. | `WhatsappLog` scoped | parcial | Ops |
| A-W02 | En tránsito | SENT en estados pending/queued/sending. | Idem | parcial | Ops |
| A-W03 | Entregados | SENT `DELIVERED`. | Idem | parcial | Ops |
| A-W04 | Leídos | SENT `READ`. | Idem | parcial | Ops |
| A-W05 | Bot comercial enviados | SENT agente `BOT_COMERCIAL`. | Idem | no | Ops |
| A-W06 | Bot comercial leídos | READ bot comercial. | Idem | no | Ops |
| A-W07 | Audios Transcritos | Logs con `es_audio=True`. | Idem | parcial | Ops |
| A-W08 | Agente IA | Logs con `agente_usado` no vacío. | Idem | parcial | Ops |
| A-W09 | Puntos Promedio | Media gamificación del filtro. | `PerfilGamificacion` | parcial | Ops |

### 2.15 Admin Medir — Videos (`section=videos`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-V01 | Aperturas | Clics en enlaces de video del informe. | `video_reporte` en contexto dashboard | parcial | Ops |
| A-V02 | Estudiantes | Personas con ≥1 apertura. | Idem | parcial | Ops |
| A-V03 | Llegaron al 100% | Completaron reproducción en reproductor propio. | Idem | parcial | Ops |

### 2.16 Admin Medir — Centro de Éxito (`?tab=retencion`)

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-CE01–06 | Paridad P-CE01…P-CE06 | Misma plantilla `centro_exito_body.html`; datos vía `analitica_retencion_portal`. | `portal/retencion_service` (import en admin) | parcial | Ops |

### 2.17 Admin Medir — Territorio (`?tab=territorio`)

Mapas y señales territoriales (conteos en banner/tarjetas según template territorial). Fuente: servicios en `core/analitica/territorio.py` / agregados geo; **parcial** alineación con P-G* (org vs global admin). Dueño: **Data / Ops**.

### 2.18 Admin Inicio — KPIs que alimentan percepción «Medir» (no sustituyen `/admin/dashboard/`)

Atajo desde Inicio: `/admin/dashboard/?tab=retencion` (`eki_panel_exec.html`). KPIs visibles en panel Inicio (`panel_snapshot.py`):

| ID | Nombre UI | Definición (1 frase) | Fuente | Cliente×línea | Dueño |
|----|-----------|----------------------|--------|---------------|-------|
| A-I01 | Estudiantes activos | Todos los estudiantes `activo=True` (global). | `panel_snapshot` | no | Ops |
| A-I02 | Certificados | Certificados `emitido=True` global. | Idem | no | Ops |
| A-I03 | Campañas | Campañas con `ejecutada=True`. | Idem | no | Ops |
| A-I04 | Avance medio | Promedio % avance solo módulos publicados WA. | `_avg_avance_pct()` | no | Data |
| A-I05 | Empresas | Clientes `activo=True`. | Idem | no | Ops |
| A-I06 | Activos (cifra rápida) | Igual A-I01 en strip superior. | `inicio_cifras` | no | Ops |
| A-I07 | Sin progreso | Activos sin filas de progreso. | Idem | no | Ops |
| A-I08 | Fallos 24 h | Fallos Twilio + Meta agregados 24h. | Logs + `meta_fallos_24h` | no | Ops |

---

## 3. Conteo B0

| Ámbito | Cajas inventariadas (IDs únicos) |
|--------|----------------------------------|
| Portal | 46 |
| Admin Medir (+ Inicio atajo) | 48 |
| **Total** | **94** |

*(Las columnas P-C01…C05 cuentan una vez como tipos de métrica; A-ME01–10 y A-CE01–06 cuentan como bloques paridad sin duplicar cada subcélula en el total.)*

---

## 4. Contradicciones obvias portal vs admin (candidatas B1)

1. **«En curso» vs «con módulos»:** Portal inicio (`resumen_dashboard_rapido`) y uso (`_ids_en_curso`) exigen avance real; `/portal/metricas/` (`calcular_metricas_empresa`) usa `n_mods > 0` sin exigir `fecha_ultimo_avance`, lo que puede contar antes que el portal de uso.
2. **«Abandono» en admin Reportes B2B (A-R04):** La UI dice «Abandono» pero la fuente `abandono_pct` es alias de **no inicio** (registrados sin avance); en portal la caja homóloga se llama **Tasa de no inicio** (P-U07) y **Abandono 2 semanas** (P-U08) es otra métrica.
3. **«Completación» Pulso (A-X02) vs culminación portal:** Admin Pulso = `ProgresoEstudiante.completado / inscripciones del filtro`; portal destacado = % registrados que terminaron al menos un curso (`culminacion_inscritos_pct`). Con varias inscripciones por persona o filtros distintos, los % divergen.
4. **«Estudiantes» Pulso (A-X01) vs «Registrados»:** Pulso cuenta estudiantes activos en scope de filtro (puede incluir sin inscripción); uso/registrados cuenta universo analítica (cohorte explícita).
5. **Activos:** **Activos 7d** (Portfolio, contrato ops) ≠ **Activos este mes** (P-U09) ≠ **Activos 30 días** (P-M10) ≠ **Activos mes** en CE (ventana `dias_activo=7` en riesgo). Misma palabra, cuatro denominadores.
6. **Certificados:** Pulso filtra por `fecha_emision` en rango; portal uso cuenta todos no anulados del universo sin acotar fechas.
7. **Cobertura:** Admin Inicio mapa (`get_cobertura_global`, todos los activos) vs portal cobertura (solo org): mismas etiquetas «participantes/municipios» con ámbitos distintos.

---

## 5. Cinco cifras del glosario — candidatas B1 (definición provisional honesta)

| Cifra | Definición provisional (1 frase) | Hoy en UI | Confianza / riesgo |
|-------|----------------------------------|-----------|-------------------|
| **Inscritos** | Número de filas `ProgresoEstudiante` (una persona puede sumar varias veces si cursa varios cursos). | P-C01, A-E01, P-CE04 | Alta en código; confusión con «registrados» (personas). |
| **En curso** | Depende de pantalla: (a) inscripción no terminada con avance real, o (b) inscripción con ≥1 módulo cerrado y no completada. | P-U02, P-H03, P-M08, A-R02 | **Baja** hasta unificar (ver contradicción 1). |
| **Culminación** | Depende de denominador: sobre inscritos del curso, sobre iniciadores, o completación Pulso sobre inscripciones filtradas. | P-U05/06, P-C03/04, A-X02 | **Media**; requiere glosario con denominador obligatorio. |
| **NPS** | % promotores (9–10) − % detractores (1–6) en notas 1–10 al cierre; 7–8 en base sin entrar al cálculo. | P-N01, A-X04, A-P05 | Alta; alinear muestra (org vs filtro vs curso). |
| **Activos WA / activos programa** | No hay una sola cifra: puede ser WA INCOMING + avance en 7d, 14d, 30d o mes calendario, siempre sobre universo distinto. | A-P01, P-U09, P-M10, P-CE03 | **Baja**; renombrar en UI o fijar North Star única (`activos_7d` ya declarada en ops). |

---

## 6. Atajos documentados

| Atajo | Destino | Cajas relevantes |
|-------|---------|------------------|
| Admin Inicio → «Ir al Centro de Éxito» | `/admin/dashboard/?tab=retencion` | A-CE01…06 |
| Admin conversaciones / panel | `?tab=retencion` | Idem |
| Portal mapa inicio | `/portal/cobertura/` | P-G01…04 |
| Admin insights mapa | `/admin/cobertura/` | Territorio / global geo |

---

## 7. Gate B0

- [x] Inventario en una frase por caja visible (portal analítica + admin Medir + atajos CE/cobertura).
- [x] Contradicciones nombradas para B1.
- [x] Cinco cifras glosario con definición honesta.
- [x] Sin cambios de código de producto.

**Siguiente slice sugerido:** B1 — glosario canon + alinear etiquetas «Abandono» / «En curso» / «Activos».