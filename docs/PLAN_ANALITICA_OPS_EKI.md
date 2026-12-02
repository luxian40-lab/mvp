# Plan Analítica ops eki (de cero)

**Fecha:** 1 de diciembre de 2026  
**Estado:** ideación aprobada → ejecución pantalla por pantalla  
**Superficie:** Admin Unfold `/admin/dashboard/` (ops eki, todos los clientes)  
**Fuera de este plan:** rediseño de Analítica del portal B2B (`/portal/analitica/`)

---

## 0. Prioridad de stack (fijado)

**No seguir inflando HTML/CSS embebido en `dashboard.html`.** Ese archivo ya es monolito; Portfolio/Glance no suman más CSS inline.

| Prioridad | Decisión | Detalle |
|-----------|----------|---------|
| **P0** | Markup Unfold (obligatorio) | Portfolio y Glance construyen UI con `{% component %}` como en `templates/admin/partials/eki_inicio.html`: `unfold/components/card.html`, `table.html`, `chart/bar.html` (y chart line cuando aplique). Referencia: [componentes Unfold](https://unfoldadmin.com/docs/components/introduction/). |
| **P0** | Unfold + tokens eki | Shell admin, tonos Cielo/Marca/Oscuro, Tailwind Unfold. |
| **P0** | `eki_analitica.css` = residual | Solo barra filtro org, semáforo y acentos del bloque Atención — **no** un sistema de diseño paralelo ni sustituto de Card/Table/Chart. Partials + CSS fuera de `dashboard.html`; retirar `.ops-*` de markup embebido en `analitica_ops_capas.html`. |
| **P0** | Partials por pantalla | Un include por capa (Portfolio, Glance); exploración sigue en tabs existentes hasta su turno. |
| **P1** | Chart.js solo series | Ya está en el dashboard; solo la curva «activos por mes» en Glance. |
| **P1** | Carbon = patrón, no npm | ≤5 KPIs, whitespace, presentación vs exploración. Sin Carbon React. |
| **P2** | Alpine (ya en Unfold) | Tabs / mostrar-ocultar sin JS nuevo. |
| **P2** | HTMX (después) | Si Cursos/CE pesan: fragmento por tab. No en el primer corte visual. |
| **No** | React, Vue, Metabase, Looker | Otro producto / otro deploy. |

**Orden de ejecución visual:** A Portfolio → B Glance → (limpiar shell) → luego exploración C–H sin reescribir datos.

---

## 1. Canvas Jobs to be Done (ops eki)

| Job | Pregunta | Frecuencia | Acción si está mal |
|-----|----------|------------|--------------------|
| Portfolio | ¿Qué cliente está flojo esta semana? | Diaria | Abrir glance de esa org |
| Salud cohorte | ¿Esta org inicia y culmina? | Diaria / semanal | Centro de Éxito / campaña |
| Reenganche | ¿A quién contactar hoy? | Diaria | Tab Centro de Éxito |
| Canal | ¿Meta/Twilio está sano? | Diaria | Alertas / IA y Twilio |
| Comercial | ¿Nat avanza? | Semanal | Tab Nat |
| Junta / funder | ¿Exporto Excel? | Mensual | Exports (exploración) |

**North Star ops:** personas con avance real en los últimos 7 días (por cliente activo).  
**Inputs:** tasa de inicio, culminación sobre iniciadores, abandono 2 semanas, NPS.  
**Guardrails:** fallos de canal (Meta/Twilio), PQRS abiertos.

---

## 2. Referentes (qué tomar / qué no)

| Referente | Tomar | No copiar |
|-----------|-------|-----------|
| Carbon dashboards | Presentación vs exploración; ≤5 KPIs; whitespace; F-pattern | Charts IBM enteros |
| Amplitude / Mixpanel | Outcomes first; sin acción = fuera; tendencias; 5–7 visuals en fold | Taxonomía de eventos SaaS |
| LMS admin (estudios UX) | Separar portfolio de cohorte con framing | Curvas de revenue |
| Multi-tenant (Notion / Linear / Arythmatic) | Selector de org como contrato; drill portfolio → tenant | White-label por cliente en admin |
| Docebo / Cornerstone (patrón) | Portfolio de orgs + deep dive por programa | Compliance SCORM |

---

## 3. Inventario tabs actuales → capas nuevas

| Hoy (tab / section) | Capa nueva | Destino |
|---------------------|------------|---------|
| *(no existía)* | **Portfolio** (Cliente = Todos) | Ranking de orgs |
| learning → reportes (sin org) | Portfolio / Exploración | Tabla orgs queda en portfolio; tablas pesadas en exploración |
| learning → reportes (con org) | **Glance** + Exploración | Glance = 5 KPIs; detalle = exploración |
| learning → métricas empresa | Exploración | Semáforos |
| learning → embudo | Exploración | Drill-down |
| learning → videos / GEI | Exploración | Links |
| retencion (Centro de Éxito) | Exploración (acción primaria) | Se mantiene; link desde Glance «Atención hoy» |
| commercial (Nat) | Exploración | Se mantiene |
| ai_ops (IA y Twilio) | Exploración / guardrail | Se mantiene |
| executive (Pulso filtros) | Exploración | Filtros + Excel; NPS vive también en Glance |
| territorio | Exploración | Se mantiene |

**Default al abrir Analítica:** tab `portfolio` (antes `learning`).

---

## 4. Capas (IA de información)

```
Abrir Analítica
    │
    ├─ Cliente = Todos  →  Capa 1 Portfolio (ranking)
    │                         └─ click org → fija ?cliente=
    │
    └─ Cliente = uno    →  Capa 2 Glance (5 KPIs + tendencia + Atención→CE)
                              └─ Capa 3 Exploración (tabs actuales)
```

**Capa 0 — Cabecera:** título «Analítica», rango de fechas, selector Cliente siempre visible, tonos Cielo/Marca/Oscuro.

---

## 4b. Mapa de pantallas (ideal)

Una **pantalla** = una pregunta + un viewport. Si no cambia la decisión, no es pantalla nueva.

### Relación con Inicio

| Pantalla | URL | Quién | Pregunta | Qué lleva | Qué no lleva |
|----------|-----|-------|----------|-----------|--------------|
| **Inicio** | `/admin/` | ops | ¿Qué pasa hoy en eki? | Pulso del día, alertas, atajos, mapa/ecosistema breve | Ranking de clientes, embudos, Excel, Nat detalle |

Inicio y Analítica no se duplican: Inicio = hoy; Analítica = profundidad y comparación.

### Analítica — presentación (capas 1–2)

| Pantalla | URL | Pregunta | En el primer viewport | Debajo / al lado | No va aquí |
|----------|-----|----------|----------------------|------------------|------------|
| **A. Portfolio** | `/admin/dashboard/` o `?tab=portfolio` (sin cliente) | ¿Qué cliente está flojo? | Cabecera + selector org=Todos + tabla rankeada: org, activos 7d, inicio %, culminación iniciadores, abandono 2s, NPS, semáforo | Link «Exploración» a tabs | Embudo por módulo, listas de personas, Excel, Nat, Twilio |
| **B. Glance org** | `?tab=portfolio&cliente=<id>` | ¿Esta org está sana? | Nombre org + 5 KPIs (activos 7d NS, inicio, culminación, abandono 2s, NPS) + semáforo + CTA Atención → CE | Serie activos 6 meses; atajos a Cursos / CE / NPS | Ranking de otras orgs; tablas de 2000 filas; filtros Excel |

Regla: **A → click org → B**. En B el selector sigue visible (cambiar org o volver a Todos).

### Analítica — exploración (capa 3)

Misma shell (`/admin/dashboard/`), otra pestaña. Org del selector se hereda cuando aplica.

| Pantalla | URL | Pregunta | Qué lleva | Qué no lleva |
|----------|-----|----------|-----------|--------------|
| **C. Cursos y avance** | `?tab=learning` (+ section) | ¿Cómo va el programa / curso? | Subnav: Reportes B2B, Métricas empresa, Embudo, Videos; link GEI; Excel | Portfolio ranking; lista de riesgo CE |
| **C1. Reportes** | `section=reportes` | ¿Resumen B2B filtrable? | Filtros org/curso/grupo/fechas; vista rápida; tablas solo con `detalle=1` | North Star portfolio |
| **C2. Métricas empresa** | `section=metricas_empresa` | ¿Semáforos vs meta? | Semáforos / metas por empresa | Embudo paso a paso |
| **C3. Embudo módulo** | `section=embudo` | ¿Dónde se caen hoy? | Posición por módulo del curso filtrado | NPS agregado |
| **C4. Videos / GEI** | videos / panel GEI | ¿Media / huella? | Conteos o link al panel GEI | Retención |
| **D. Centro de Éxito** | `?tab=retencion` | ¿A quién contacto hoy? | Riesgo, mapa de caídas, recomendaciones, consultor (exige org) | Portfolio; Nat |
| **E. Nat / comercial** | `?tab=commercial` | ¿Nat y pipeline? | Sesiones, catálogo, señal comercial, Excel | KPIs de curso |
| **F. IA y Twilio** | `?tab=ai_ops` | ¿Canal / bot sano? | Entregas, activaciones IA, auditoría Twilio/Meta | Culminación de curso |
| **G. Pulso (filtros)** | `?tab=executive` | ¿KPI filtrable + Excel junta? | Strip quiet (estudiantes, completación, certs, NPS, clientes) + progreso curso + Más datos; Excel | Default al abrir Analítica (eso es Portfolio) |
| **H. Territorio** | `?tab=territorio` | ¿Dónde están en el mapa? | Mapa / señales territoriales | Tabla de ranking orgs |

### Pantallas que no abrimos en Analítica

| Pantalla | Dónde vive | Por qué no en Analítica |
|----------|------------|-------------------------|
| Conversaciones WA | `/admin/conversaciones/` | Operar mensaje a mensaje |
| Campañas / envíos | Admin Campañas | Ejecución, no lectura de salud |
| Course Engine / Fábrica | Portal / curso | Contenido, no métrica ops |
| Portal Analítica B2B | `/portal/analitica/` | Lectura del cliente; otro plan |

### Flujo ideal (ops)

```
Inicio (pulso hoy)
   │
   └─ Analítica
         ├─ A Portfolio ──click──► B Glance org
         │                            ├─► D Centro de Éxito
         │                            ├─► C Cursos (embudo / reportes)
         │                            └─► G Pulso si necesita Excel/filtro fino
         ├─ E Nat (semanal)
         ├─ F Canal (si hay alerta)
         └─ H Territorio (cuando toca cobertura)
```

### Wireframes por pantalla (revisión ops)

#### A — Portfolio (hecho 2c)

- **Pregunta:** ¿Qué cliente está flojo esta semana?
- **Layout:** cabecera Analítica → barra filtro (org = Todos) → tabla Unfold/estilo Table.
- **Columnas fijas:** Organización (link) | Activos 7d (NS) | Inicio % | Culminación iniciadores % | Abandono 2s % | NPS | Semáforo.
- **Orden default:** activos 7d desc; empate por nombre.
- **Vacío:** «No hay organizaciones activas.»
- **Click fila/nombre → B** con `?cliente=`.
- **Fuera:** embudo, personas, Excel, Nat, Twilio.
- **Stack:** primero `{% component %}` Unfold (Table dentro de Card si aplica); `eki_analitica.css` solo barra filtro org y semáforo; sin CSS inline nuevo en `dashboard.html`.

#### B — Glance org (hecho 2d)

- **Pregunta:** ¿Esta org está sana?
- **Layout:** misma barra (org seleccionada) → título org → strip 5 KPI (Card) → bloque Atención (semáforo + link CE + atajo Cursos) → serie Chart.js activos 6 meses.
- **KPIs:** Activos 7d · Inicio % · Culminación iniciadores · Abandono 2s · NPS.
- **Selector:** cambiar org o «Todos» vuelve a A.
- **Fuera:** ranking de otras orgs; tablas pesadas; Excel.
- **Stack:** primero `{% component %}` Unfold (Card KPI, Chart serie vía componente); `eki_analitica.css` solo semáforo/Atención; Chart.js solo la serie, preferible embebido en componente Unfold.

#### C — Cursos (hecho copy/nav)

- Subnav intacta (Reportes / Métricas empresa / Embudo / Videos / GEI).
- Hereda `cliente` del selector cuando exista.
- Tablas pesadas solo con `detalle=1`.
- No mezclar portfolio en esta vista.
- Job visible: ¿Cómo va el programa / curso?

#### D — Centro de Éxito (hecho copy/nav)

- Job: ¿a quién contacto hoy?
- Exige org; desde B el CTA «Atención hoy» aterriza aquí.
- No tocar lógica CE en el corte visual A/B.

#### E — Nat / comercial (hecho copy/nav)

- Job: ¿Nat y pipeline comercial?

#### F — IA y Twilio (hecho copy/nav)

- Job: ¿Canal y bot sano (Meta/Twilio)?

#### G — Pulso (filtros) (hecho copy/nav)

- Job: ¿KPI filtrable y Excel para junta?
- No es default al abrir Analítica (default = Portfolio).

#### H — Territorio (hecho copy/nav)

- Job: ¿Dónde están en el mapa?

---

## 5. Contrato de métricas (R2)

Misma definición que portal donde el nombre coincide. Universo: `portal.analitica_universo.estudiantes_analitica(org)`.

| KPI | Universo | Fórmula |
|-----|----------|---------|
| Activos 7d (North Star) | analitica | personas con avance o mensaje INCOMING en 7 días |
| Tasa de inicio | analitica | iniciaron (avance real) / registrados |
| Culminación iniciadores | analitica | terminaron / iniciaron (inscripciones o personas según servicio portal) |
| Abandono 2 semanas | analitica | en curso sin actividad 14d / en curso |
| NPS | notas de cierre activas | % promotores (9–10) − % detractores (1–6) |

Implementación: `core/analitica/ops_contrato.py` + `portal/ops_analitica.py` (reexport en `portal/curso_flujo_service.py` por el freno core→portal).

---

## 6. Qué sí / qué no

**Sí:** capas Portfolio → Glance → Exploración; unificar NPS; CE como acción; alma híbrida; stack §0; **componentes Unfold obligatorios en Portfolio y Glance (Card/Table/Chart)**; este documento.

**No:** rediseñar portal Analítica; métricas sin test; Course Engine en Analítica; duplicar Inicio; reescribir webhooks; BI embebido; React/Carbon npm; más CSS inline en `dashboard.html`.

---

## 7. Fases de implementación

| Fase | Entrega | Estado |
|------|---------|--------|
| 0 | MD + mapa pantallas + **stack P0** | hecho |
| 1 | Contrato + tests R2 | hecho |
| 2 | Shell + Portfolio/Glance funcionales (SSR) | hecho (CSS aún inline) |
| **2b** | **P0 visual:** `eki_analitica.css` + partials limpios; quitar CSS de `analitica_ops_capas.html` | hecho |
| **2c** | **Pantalla A** pulida (tabla, orden, vacío, link a B) | hecho |
| **2d** | **Pantalla B** pulida (5 Cards, Atención, Chart.js) | hecho |
| **2e** | **Rehacer A/B con componentes Unfold (Card/Table/Chart)** | hecho |
| 5 | Exploración C–H (nav/copy; HTMX solo si hace falta) | hecho (copy/nav) |
| 6 | QA tonos Cielo/Marca/Oscuro (shell + ops sin blanco fijo) | hecho |
| **7** | **Export Excel + PDF Portfolio/Glance** | hecho |

---

## 8. Criterio de listo

- [x] Analítica = ops multi-cliente; portal = cliente (escrito aquí).
- [x] North Star + 4 inputs + guardrails nombrados.
- [x] Tabs mapeados a capas (sección 3).
- [x] Stack P0 fijado (§0).
- [x] Wireframes A–H en §4b.
- [x] Fase 2b–2c: CSS externo + A Portfolio pulida.
- [x] Fase 2d: B Glance pulida (Cards + Chart.js).
- [x] Fase 2e: A/B migrados a componentes Unfold (Card/Table/Chart); CSS residual solo filtro/semáforo/Atención.
- [x] Exploración C–H revisada pantalla por pantalla (copy/nav; datos intactos).
- [x] Fase 6: tonos Cielo/Marca/Oscuro en Analítica (`--eki-box-bg` / primary); CSS ops sin `#fff` fijo.
- [x] Fase 7: Descargar Excel y PDF en Portfolio/Glance (`analytics/exports.py`).
