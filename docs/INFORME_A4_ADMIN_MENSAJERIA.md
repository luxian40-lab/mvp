# Informe A4 — Admin Mensajería (Meta / ops WA)

Fecha: 2 de diciembre de 2026. Worktree `C:\Users\luxia\eki_wt\t2_t6_m1`, rama `slice/t2-t6-m1`, tip `origin/main` (`6fd360cb`).  
Fuentes: `mvp_project/unfold_admin.py`, `docs/INFORME_A0_INVENTARIO_ADMIN.md`, `docs/PLAN_ADMIN_UNFOLD_CLARIDAD.md`, `core/admin_vistas/admin_command_search.py`, `core/admin_vistas/views_lineas_admin.py`, `core/admin/campana_meta.py`, `core/admin/campanas.py`, `core/admin/plantilla_meta_admin.py`, `core/admin/lineas.py`, `core/avisos/admin.py`, `core/admin/grupos.py` (EnvioProgramado), `core/urls/admin_urls.py`.  
**Solo documentación en el commit principal del slice.** Código opcional = atajo «Campañas» (véase abajo).

## Alcance

Corte **Admin A4** del plan de estabilización: todo lo que Ops/Growth usa para **líneas, lanzamientos Meta, plantillas, avisos automáticos, auditoría WA y atajos de envío** visibles sin catálogo Django (`show_all_applications: False`).

## Fuera de alcance (A4)

- Cuerpo del webhook Twilio/Meta, motor de conversación, estados `core/conversacion/`.
- Flags `EKI_LINEAS_BD_ENABLED`, `EKI_CAMPANA_*`, beats Celery (solo se documentan en copy de admin).
- Portal, Aprende LMS, certificados masivos (atajo Ctrl+K aparte).
- Deploy y `eb deploy`.

## Tabla por ítem

Leyenda **flujo 3 clics**: ¿llega la tarea frecuente en ≤3 clics desde Mensajería o atajo equivalente?  
Leyenda **densidad**: Baja / Media / Alta.  
Leyenda **riesgo**: WA (envío masivo / plantilla), PII, DEL (borrado), OPS (confusión canal).

| Ítem (menú / pantalla / acción) | Quién lo usa | Nombre claro (sí/no + propuesta) | Flujo 3 clics | Densidad | Riesgo equipo | Decisión |
|---|---|---|---|---|---|---|
| **Mensajería → Líneas** `/admin/lineas/` | Ops / Ing | **Parcial.** «Líneas» suena editable; la pantalla es **solo lectura** de variables/env (`fichas_admin()`). Propuesta sidebar: **«Estado de líneas (solo lectura)»**. | Sí (1 clic). | Baja (fichas HTML). | OPS: guardar en org no cambia envío si flag apagado. | **Renombrar** ítem menú (slice PLAN claridad §1); **dejar** ruta. |
| **`LineaWhatsapp`** `/admin/core/lineawhatsapp/` (huérfano) | Ing / SRE | **No** en flujo Ops. Ficha pide WABA, phone id, cursos; **no** advierte que con `EKI_LINEAS_BD_ENABLED` apagado no manda. | No en sidebar (URL). | Media. | WA alto si creen que editar fila cambia producción. | **Acción nueva:** segundo ítem «Líneas en base» + banner flag en ficha (PLAN claridad §1). |
| **Mensajería → Campañas** `core_campanameta_changelist` | Ops / Growth | **Sí** en menú; listado 4 columnas + acciones fila (enviar, programar, duplicar). | Sí → Añadir / fila. | Media (UI JS audiencia). | **WA alto** (plantilla aprobada + audiencia). | **Dejar**; confirmación envío ya en diálogo; **partir** `campana_meta.py` al tocar (R6). |
| **Atajo superior «Campañas»** `SITE_DROPDOWN` | Ops diario | **No.** Mismo título que sidebar pero abre **`core_campana_changelist` (Twilio legado)** — hallazgo A0. | 1 clic… al modelo equivocado. | — | OPS + WA (lanzar HX Twilio creyendo que es Meta). | **P0:** apuntar a `core_campanameta_changelist` o renombrar atajo «Campañas Twilio (legado)». |
| **`Campana` Twilio** `core/admin/campanas.py` | Ops histórico | **Parcial** en ficha (tabs Mensaje inicial / Plantilla); verbose «Campañas». | Huérfano salvo atajo/Ctrl+K. | Media listado (6 cols OK). | WA legado + inscripción curso. | **Esconder** del flujo principal; **renombrar** menú interno «Campañas Twilio (histórico)»; mantener solo consulta. |
| **Campaña Meta → audiencia / enviar** (`campana_meta_admin.js`, vistas `audiencia`, `lista`, `enviar`) | Growth | **Sí** en ficha. | 2–3 clics desde lista. | Alta en ficha larga. | WA; PII en vista previa números. | **Dejar**; R6 al tocar envío. |
| **Ctrl+K modelo + búsqueda «campaña»** | Ops | **No.** `EKI_COMMAND_SEARCH_MODELS` incluye `core.Campana`, no `CampanaMeta`; callback líneas 179–188 abre ficha **Campana** por nombre. | 1–2 clics al legado. | — | OPS. | **P0 acción nueva** (slice PLAN §1): sustituir por `CampanaMeta` + atajos Plantilla/Aviso/Recordatorio. |
| **Calendario** `/admin/calendario/` (Ctrl+K «calendario») | Ops | **Parcial.** Solo **Campana** Twilio pendientes/ejecutadas (`calendario_campanas_view`). | Paleta, no sidebar. | Baja. | OPS (Meta no aparece). | **Renombrar** «Calendario campañas Twilio»; **acción nueva:** vista o filtro CampanaMeta programadas. |
| **`/admin/campana-meta/`** (`campana_meta_dia_view`) | Ops puntual | Fuera sidebar; propósito día Meta (verificar en manual). | No. | Media. | WA. | **Dejar**; documentar en Manual §Mensajería o enlazar desde Campañas Meta. |
| **Mensajería → Plantillas Meta** | Ops / Growth | **Sí**; badge nav `plantillas`; editor + sync Meta. | Sí. | **Alta:** 9 columnas en changelist. | WA (rechazo Meta, categoría). | **Dejar**; al tocar UI recortar a ≤6 cols visibles + detalle; **partir** `plantilla_meta_admin.py` (R6). |
| **Mensajería → Avisos de módulo** | Ops | **Sí**; copy flag servidor en `col_estado`; prueba solo números internos. | Sí. | Media ficha (tabla calendario). | WA automático masivo. | **Dejar**; **renombrar** opcional «Aviso: módulo disponible (Meta)». |
| **Mensajería → Recordatorios de curso** | Ops | **Sí**; reglas días/hora/Bogotá claras en columnas. | Sí. | Media. | WA reenganche. | **Dejar**; enlace desde Manual (CONTINUAR_EKI ya describe negocio). |
| **`AvisoModuloEnviado` / `RecordatorioCursoEnviado`** | Ops soporte | **Sí** en admin; solo lectura; huérfanos del sidebar. | No (URL / related). | Media volúmenes. | PII en raw_id estudiante. | **Esconder** menú; **acción nueva:** enlace «Ver envíos» desde ficha aviso/recordatorio. |
| **`EnvioProgramado`** admin + inline en `Campana` | Ops legacy | **Parcial** (emojis fieldsets). Huérfano; también inline campaña Twilio. | No. | Media. | WA programado. | **Esconder** hasta enlace desde Campañas Meta o deprecar con Twilio; **partir** junto `grupos.py` si se toca (A2). |
| **`WhatsappLog`** changelist | Ops / SRE soporte | **Parcial** (título «conversaciones del chatbot»); **fuera del menú a propósito** (A0). Ctrl+K teléfono / triage códigos. | 2+ (paleta o Analítica). | **Alta** (100/pág, PII, exports CSV/Excel). | PII + volumen BD. | **Dejar** fuera sidebar; **acción nueva:** entrada paleta «Triage WA»; retención según `POLITICA_CONSERVACION_DATOS`. |
| **`EnvioLog`** | Ops histórico Twilio | Huérfano; enlazado a `Campana`. Paleta «envío fallido». | Paleta. | Media. | PII. | **Dejar** para legado; no mezclar con `EnvioCampanaMeta` (solo ficha Meta). |
| **`MediaPaqueteEntrega`** | SRE / Ops media | Huérfano; enlace desde dashboard Analítica. Recuperación 63019/63021. | 3+ (dashboard). | Media. | WA pedagógico. | **Acción nueva:** ítem Mensajería «Paquetes media fallidos» o mantener solo Analítica con copy claro. |
| **Entregas bandeja FIFO + `OutboxEnvio`** | SRE / Ops escalabilidad | **No hay admin** registrado (`EntradaBandeja`, `OutboxEnvio` solo tests/backend; flag `EKI_OUTBOX_ENVIO` off). A0 los previó en Mensajería. | No. | — | OPS ciego ante cola atascada. | **Acción nueva (A6/SRE):** pantalla read-only estados outbox + bandeja; no bloquea hoy. |
| **`EventOutbox`** (lago) | Data / SRE | Fuera Mensajería producto (A6). | No. | — | PII en raw. | **Esconder** de A4; no confundir con `OutboxEnvio`. |
| **Push recordatorios** `/admin/push-estudiantes/` (Ctrl+K «push») | Ops reenganche | **Sí** en paleta; no en grupo Mensajería. | Ctrl+K. | Media página custom. | WA puntual masivo. | **Dejar**; **acción nueva:** cross-link en Manual Mensajería (relacionado A2). |
| **Conversaciones** atajo top (no Mensajería) | Ops soporte | **Sí**; inbox staff vs log auditoría. | 1 clic. | Alta inbox. | PII. | **Dejar**; diferenciar copy «Inbox» vs «WhatsappLog auditoría». |
| **Manual** § plantillas / avisos | Ops | Depende de `docs/EKI_UNFOLD_ADMIN.md` y CONTINUAR. | Manual. | — | OPS. | **PM:** alinear tras fixes atajo/paleta. |

## Archivos grandes (regla R6)

| Artefacto | Medida (tip `6fd360cb`, dic 2026) | Decisión |
|---|---|---|
| `core/admin/campanas.py` | **~936 líneas** (`CampanaAdmin`, `WhatsappLogAdmin`, `EnvioLog`, `MediaPaqueteEntrega`, …) | **Partir al tocar (R6):** extraer `whatsapplog_admin.py`, `enviolog_admin.py`, `media_paquete_admin.py` — **un extracto por commit**, sin cambiar envío. |
| `core/admin/campana_meta.py` | **~735 líneas** | **Partir al tocar:** vistas audiencia/lista/envío en módulos separados; mantener URLs. |
| `core/admin/plantilla_meta_admin.py` | **~740 líneas** | **Partir al tocar:** editor vs listado/sync. |
| `core/avisos/admin.py` | ~292 líneas | **Dejar** hasta crecer; avisos + recordatorios ya legibles. |

## Hallazgos que bloquean confianza (solo UX/ops)

1. **Dos «Campañas»:** sidebar Meta vs atajo superior y Ctrl+K Twilio (`Campana`).
2. **Dos «Líneas»:** menú lectura vs `LineaWhatsapp` editable oculto; pestaña org cliente redirige al panel que no edita.
3. **Calendario y EnvioLog** siguen el mundo Twilio; lanzamientos producto viven en CampanaMeta.
4. **Salud de entrega moderna** (`OutboxEnvio`, bandeja) sin superficie admin — solo tests y flags.
5. **Plantillas Meta** changelist denso (9 columnas) en pantallas 1366px.

## Decisiones P0 (prioridad producto)

| # | Decisión | Tipo | Por qué P0 |
|---|---|---|---|
| **P0-1** | **Alinear atajo superior «Campañas»** con `core_campanameta_changelist` (o renombrar explícitamente legado). | Renombrar / link | Ops abre Twilio creyendo que lanza Meta; contradice sidebar y canal principal Meta (regla 13). |
| **P0-2** | **Paleta Ctrl+K:** quitar `core.Campana` de `search_models` y búsqueda por nombre; priorizar `CampanaMeta`, PlantillaMeta, avisos/recordatorios (PLAN claridad slice 1). | Acción nueva | Mismo error que P0-1 en el atajo más usado tras Inicio. |
| **P0-3** | **Distinguir «Estado de líneas» vs «Líneas en base»** y banner `EKI_LINEAS_BD_ENABLED` en ficha. | Renombrar + copy | Editar WABA en BD sin efecto engaña a Ops; hoy el menú apunta solo a lectura. |

Relacionado **A2 P0-2** (Megáfono / campos `WhatsappLog`): sigue siendo confianza WA pero el fix es en `estudiantes.py`, no en este menú.

## Qué no tocar en A4 (doc)

- Lógica de envío Meta Graph, tasks `masivo`, audiencia `campana_audiencia.py`.
- Webhook, motor, flags de línea/campaña (salvo copy visible).
- Prender `EKI_OUTBOX_ENVIO` u otros flags.

## Criterio de listo (checklist A4 doc)

- [x] Tabla por ítem Mensajería + atajos Campañas/WhatsappLog/push/outbox huérfanos.
- [x] Decisión **partir `campanas.py` / `campana_meta.py` / `plantilla_meta_admin.py` al tocar (R6)**.
- [x] Top 3 decisiones P0 documentadas.

## Pasa a

- **Dev:** commit opcional P0-1 (`unfold_admin.py`); luego slice PLAN claridad §1 (P0-2 paleta, P0-3 líneas).
- **UX:** renombres «Estado de líneas», «Campañas Twilio (histórico)», densidad plantillas.
- **QA:** smoke atajo Campañas → changelist Meta; Ctrl+K «campaña»; prueba aviso/recordatorio solo número interno; `test_lineas_admin` / `test_admin_campanas` si hay cambio menú.