# Informe A6 — Admin Sistema + Medir (infra, analítica, huérfanos)

Fecha: 2 de diciembre de 2026. Worktree `C:\Users\luxia\eki_wt\slice_a6`, rama `slice/admin-a6-sistema`, tip `origin/main` (`f3d14a4c`).  
Fuentes: `mvp_project/unfold_admin.py`, `core/urls/admin_urls.py`, `core/admin/sistema.py`, `core/admin/audit.py`, `learning/admin.py`, `core/admin_vistas/views_infra_admin.py`, `core/analitica/infra_monitor.py`, `core/admin_vistas/dashboard_unificado.py`, `core/views/admin_panel.py`, `core/admin_vistas/views_analytics.py` (`gei_panel_view`), `core/admin_vistas/views_retencion_admin.py`, `core/admin_vistas/views_cobertura_admin.py`, `core/admin_vistas/admin_command_search.py`, `docs/INFORME_A0_INVENTARIO_ADMIN.md`, `docs/INFORME_A1_ADMIN_INICIO.md`, `docs/INFORME_A4_ADMIN_MENSAJERIA.md`, `docs/POLITICA_CONSERVACION_DATOS_EKI.md`, `docs/CONTRATO_SENALES_IQ_RURAL_EKI.md`, plan estabilización § Admin A6.  
**Documentación + P0 de copy opcional.** No prende bandeja/outbox ni cambia métricas de envío.

## Alcance

Corte **Admin A6** del plan estabilización (Admin + analítica): lo que Ops / Data / SRE usa en sidebar **Sistema** y **Medir**, más pantallas huérfanas relacionadas (conservación vs retención pedagógica, Entregas, territorio, AI Ops, infra, flags).

## Fuera de alcance

- Cuerpo del webhook Twilio/Meta, motor de conversación, jobs de purga (bloque 7b).
- Prender `EKI_BANDEJA_ENTRADA` / `EKI_OUTBOX_ENVIO` o UI operativa de cola (solo decisión de producto).
- Pantalla **«Conservación de datos»** (Ley 1581) — aún no implementada; solo canon en `docs/POLITICA_CONSERVACION_DATOS_EKI.md`.
- Deploy, merge a `main`, analítica portal B2B (`/portal/…`).
- Partir monolitos salvo anotación R6 al tocar.

---

## Retención pedagógica vs conservación de datos (obligatorio)

| Concepto | Qué es | Superficie admin hoy | Decisión |
| --- | --- | --- | --- |
| **Retención / Centro de Éxito** | Riesgo de abandono, cohortes, consultor de reenganche | `/admin/dashboard/?tab=retencion`, atajo superior «Centro de Éxito», `/admin/retencion/` (redirect 302 al tab) | **Dejar**; copy debe decir **abandono pedagógico**, no Ley 1581. |
| **Conservación de datos** | Plazos de logs, PII, bandeja/outbox, `WhatsappLog` (Ley 1581 borrador) | **No hay pantalla.** Solo doc `POLITICA_CONSERVACION_DATOS_EKI.md` + FAQ Manual | **Acción nueva (post-7b Legal):** menú Sistema «Conservación de datos» read-only; **no** confundir con tab retención. |

---

## Entregas (bandeja + outbox) — decisión A6 (hereda A1 P0-3 / A4)

| Pieza | Estado admin | Flags (default código `settings.py`) | Decisión |
| --- | --- | --- | --- |
| `EntradaBandeja` | Sin ModelAdmin | `EKI_BANDEJA_ENTRADA` → `false` si env vacío | **Acción nueva:** ítem futuro en **Mensajería** o **Sistema** «Entregas (solo lectura)» — conteos por estado, sin replay ni borrado; **no prender flags** en este slice. |
| `OutboxEnvio` | Sin ModelAdmin | `EKI_OUTBOX_ENVIO` → `false` si env vacío (prod puede tener ON vía EB — no usar cifras inventadas en Inicio) | Igual que bandeja; exponer `INCIERTO` / latencia cuando exista UI. |
| `EventOutbox` | Changelist en catálogo oculto (`sistema.py`) | No es flag de envío | **Esconder** del flujo Ops; etiqueta interna «Lago territorial / telemetría», no «outbox de WhatsApp». |

---

## Tabla por ítem

Leyenda **flujo 3 clics**: ¿llega la tarea frecuente en ≤3 clics desde sidebar Medir/Sistema, atajo superior o Ctrl+K?  
Leyenda **densidad**: Baja / Media / Alta.  
Leyenda **riesgo**: OPS (confusión), PII, WA, SRE (escala), LEGAL.

### Sidebar **Sistema**

| Ítem | Quién | Nombre claro | Flujo 3 clics | Densidad | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- | --- |
| **Infraestructura** `/admin/infra/` | SRE / Ing | **Sí.** «Cuándo crecer» Redis/Celery/RDS/S3, latido beat, % canal vacío 24 h. | 1 clic sidebar o Ctrl+K «infra». | Media-alta (cards + advisor). | SRE: malinterpretar ACTUAR; OPS mezcla con Analítica. | **Dejar** ruta; Manual §infra; umbral en `docs/UMBRAL_S3_RDS.md`. |
| **Configuración global** `core_configuracionglobal_change` | Ops / Ing | **Sí** singleton (diploma Meta, habeas, línea 2, Twilio habeas legado). Redirige changelist → única fila. | 2 clics (Sistema → editar). | Media (tabs Unfold). | WA + LEGAL (plantillas diploma/habeas). | **Dejar**; Ctrl+K «config global»; no duplicar en org sin necesidad. |
| **Auditoría** → `learning_auditlog_changelist` | Ops certificados / Legal | **Parcial.** Título «Auditoría» suena cumplimiento general; modelo = **trazas de certificados** (`AuditLogAdmin` en `core/admin/audit.py`). | 2 clics. | Media listado. | LEGAL: confundir con conservación logs. | **Renombrar** menú a «Trazas de certificados» (P0-1). |
| **Conservación de datos** (planeado) | Legal / Ops | **No existe UI.** | No. | — | LEGAL + OPS. | **Acción nueva (R6 producto):** pantalla read-only política + conteos; enlace desde Sistema. |

### Sidebar **Medir**

| Ítem | Quién | Nombre claro | Flujo 3 clics | Densidad | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- | --- |
| **Analítica** `/admin/dashboard/` | Data / Ops | **Sí.** Shell unificada: Portfolio (default), Cursos y avance, Centro de Éxito, Nat, IA/Twilio, Pulso, Territorio. | 1 clic sidebar; atajo superior «Analítica». | **Alta** (`dashboard.html` ~2.2k líneas template). | OPS: demasiadas pestañas; PII en drill-down. | **Dejar**; B0 sigue refinando tabs; **partir** `admin_panel.py` + `dashboard_unificado.py` al tocar (R6). |
| **GEI** `/admin/gei/panel/` | Data / Ops | **Sí** recolección ficha GEI (completitud, variables, org). | 1 clic. | Media. | PII en fichas. | **Dejar**; doc `INSTRUCTIVO_EKI_RECOLECCION_GEI.md`; no mezclar con tab Territorio. |

### Atajos superiores (relacionados A6)

| Ítem | Quién | Nombre claro | Flujo 3 clics | Densidad | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- | --- |
| **Centro de Éxito** `?tab=retencion` | Ops CS | **Parcial** vs nombre «retención legal». | 1 clic dropdown. | Alta (misma shell). | LEGAL + OPS. | **Renombrar** copy a «abandono» donde aplique (P0-2 atajo/paleta). |
| **Analítica** (dropdown) | Ops | **Sí.** | 1 clic. | Alta. | — | **Dejar.** |

### Huérfanos y catálogo oculto (`show_all_applications: False`)

| Ítem | Quién | Nombre claro | Flujo 3 clics | Densidad | Riesgo | Decisión |
| --- | --- | --- | --- | --- | --- | --- |
| **`/admin/retencion/`** | Ops | **Sí** como alias; implementación = redirect a `?tab=retencion`. POST `/admin/retencion/agente/` = consultor JSON. | URL directa / bookmark. | — | Confusión con conservación. | **Dejar** redirect; documentar alias; **no** promover como «retención de datos». |
| **`/admin/cobertura/`** | Data / Ops | **Sí** mapa Colombia (Leaflet). | Ctrl+K «cobertura»; tab **Territorio** en Analítica también consume APIs. | Media. | PII geo agregada. | **Dejar** huérfano; opcional ítem Medir futuro. |
| **Tab Territorio y señales** (dashboard) | Data / Ing | **Parcial.** Incluye partial `eki_territorio_senales.html` + mapa. | 2 clics (Analítica → tab). | Media-alta. | OPS vs IQ Rural contrato. | **Dejar**; no duplicar con GEI. |
| **`SenalTerritorial` / `AlertaTerritorial` admin** | Data / Ing | **No** en sidebar; changelist con acciones validar/cerrar. | URL / permiso. | Media. | PII territorial. | **Esconder** menú; **acción nueva:** enlace desde tab Territorio o SRE playbook. |
| **`EventOutbox` admin** | Data lake | **No** claro para Ops (distinto de `OutboxEnvio`). Solo lectura. | URL. | Alta volumen. | PII + OPS confusión nombres. | **Esconder**; renombrar mentalmente «Lago de eventos». |
| **`EventoIA` + AI Ops** `/admin/ai-ops/eventos/`, replay | Ing / Data | **Parcial.** Listado custom + tab `ai_ops` en dashboard; `EventoIA` en app `analytics` proxy. | 3+ clics. | Alta. | PII previews. | **Dejar** huérfanos; tab dashboard como entrada Ops; replay para debug. |
| **`WebhookFallido` admin** | SRE | Solo lectura; payload con teléfono. | Catálogo oculto. | Media. | PII. | **Dejar** fuera menú; relacionar con infra purga 10 días. |
| **Redirects legacy** `dashboard-antiguo`, `dashboard-metrics`, `dashboard-gerencial` | — | Compat URLs. | — | — | OPS bookmark viejo. | **Dejar** redirects; no promover en Manual. |
| **Entregas** (`EntradaBandeja`, `OutboxEnvio`) | SRE | **No hay admin** (ver tabla Entregas). | No. | — | OPS ciego cola. | **Acción nueva** read-only; **no flags** en A6. |
| **`WhatsappLog` + política** | Ops / Legal | Conservación 24 meses (borrador política); **no** pantalla. | Paleta / Analítica. | Alta. | PII + LEGAL. | **Dejar** fuera sidebar (A4); UI conservación futura. |
| **Flags escalabilidad** `EKI_BANDEJA_ENTRADA`, `EKI_OUTBOX_ENVIO`, … | SRE | Visibles solo en copy de fichas / tests / EB; **no** panel flags. | No. | — | OPS prende sin UI. | **Documentar**; **no** toggles en admin A6. |

---

## Archivos grandes (R6)

| Artefacto | ~líneas (tip `f3d14a4c`) | Decisión |
| --- | ---: | --- |
| `core/views/admin_panel.py` | ~1114 | **Partir al tocar:** `dashboard_unificado` + conversaciones fuera del monolito. |
| `core/admin_vistas/dashboard_unificado.py` | ~653 | **Partir al tocar:** tab builders (`retencion`, `territorio`, `portfolio`) un módulo por commit. |
| `core/admin_vistas/views_analytics.py` | ~778 | **Partir al tocar:** GEI panel vs legacy `dashboard_analytics`. |
| `core/analitica/infra_monitor.py` | ~1054 | **Partir al tocar:** snapshot vs advisor rules; no mezclar con UI template. |
| `core/admin/sistema.py` | ~577 | **Partir al tocar:** Config global + territorial + EventOutbox en archivos separados. |
| `core/templates/admin/dashboard.html` | ~2277 | **Partir al tocar:** partials por tab, no reescribir métricas en el mismo commit. |
| `core/templates/admin/infra_monitor.html` | ~585 | **Dejar** hasta rediseño SRE. |

---

## Hallazgos que bloquean confianza

1. **«Auditoría» en Sistema ≠ auditoría de datos:** solo certificados; conservación Ley 1581 no tiene menú.
2. **Tres «outboxes» en la cabeza del equipo:** `OutboxEnvio` (WA), `EventOutbox` (lago), cola Celery — sin UI Entregas.
3. **Retención pedagógica** bien ubicada en Analítica pero el vocablo «retención» choca con compliance.
4. **Territorio** repartido: tab dashboard, `/admin/cobertura/`, modelos admin ocultos — sin dueño único en sidebar.
5. **A0 desactualizado en Sistema:** hoy hay Config global + Auditoría (post Slice 1); A0 listaba solo Infra.

---

## Decisiones P0

| # | Decisión | Tipo | Por qué |
| --- | --- | --- | --- |
| **P0-1** | Sidebar Sistema: «Auditoría» → **«Trazas de certificados»** (misma URL `learning_auditlog`). | Renombrar | Ops/Legal buscan conservación de logs y abren certificados. |
| **P0-2** | Distinguir **Centro de Éxito (abandono)** vs **Conservación de datos** en atajo superior y Ctrl+K + FAQ Manual. | Renombrar / doc | Ley 1581 y abandono pedagógico son productos distintos (`POLITICA_CONSERVACION_DATOS_EKI.md` §3). |
| **P0-3** | **Entregas bandeja + outbox:** menú read-only futuro (Mensajería o Sistema); métricas duplicados/latencia/`INCIERTO` cuando haya UI; **no prender flags** en admin sin pantalla. | Acción nueva | Cierra deuda A1/A4; cifra falsa peor que «sin dato». |

---

## Criterio de listo A6

- [x] Tabla Sistema + Medir + huérfanos (conservación, retención, Entregas, territorio, infra, AI Ops, AuditLog).
- [x] Top 3 P0 documentados.
- [x] R6 anotado.
- [x] Distinción explícita retención vs conservación.

## Pasa a

- **Dev (opcional slice):** P0-1/P0-2 copy en `unfold_admin.py`, `admin_command_search.py`, FAQ `instrucciones.html`.
- **B0–B3:** profundizar tabs Analítica sin duplicar Inicio.
- **Legal + 7b:** aprobar plazos → pantalla Conservación.
- **SRE:** UI Entregas read-only + enlaces desde `/admin/infra/` cuando existan métricas outbox.
- **QA:** smoke `/admin/infra/`, `/admin/dashboard/?tab=retencion`, sidebar «Trazas de certificados», Ctrl+K «conservación» vs «retención».