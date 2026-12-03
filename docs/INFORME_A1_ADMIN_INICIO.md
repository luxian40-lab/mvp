# Informe A1 — Admin Inicio + Conversaciones

Fecha: 2 de diciembre de 2026. Worktree `C:\Users\luxia\eki_wt\slice_a1`, rama `slice/admin-a1-inicio`, tip `origin/main` (`678918da`).  
Fuentes: `mvp_project/unfold_admin.py`, `templates/admin/index.html`, `templates/admin/partials/eki_inicio.html`, `templates/admin/partials/eki_panel_exec.html`, `core/admin/home_data.py`, `core/admin_vistas/panel_snapshot.py`, `core/admin_vistas/views_admin_panel.py`, `core/views/admin_panel.py` (`conversaciones_view`), `core/analitica/conversaciones_service.py`, `docs/INFORME_A0_INVENTARIO_ADMIN.md`, plan estabilización § Admin A1.  
**Documentación + P0 de copy opcional.** No prende bandeja/outbox ni cambia métricas de envío.

## Alcance

Corte **Admin A1**: lo que Ops ve en el **turno diario** — Inicio (`/admin/`) y Conversaciones (`/admin/conversaciones/`), más atajos superiores del mismo grupo.

## Fuera de alcance

- Analítica `/admin/dashboard/` y Centro de Éxito (B0–B3 / Medir).
- Entregas bandeja/outbox (A4/A6; sin admin registrado hoy).
- Partir `admin_panel.py` / `panel_snapshot.py` salvo R6 al tocar.
- Prender `EKI_BANDEJA_ENTRADA` / `EKI_OUTBOX_ENVIO`.

## Tabla por ítem

| Ítem | Quién | Nombre claro | Flujo 3 clics | Densidad | Riesgo | Decisión |
|---|---|---|---|---|---|---|
| **Operación → Inicio** `admin:index` | Ops diario | **Sí.** | 1 clic / atajo. | Media (líneas + cifras + acciones + chart). | OPS: confiar en cifras sin glosario. | **Dejar** ruta; **P0** alinear copy canal (Meta primero). |
| **Datos vivos del Inicio** `home_data.home_para` → `eki_inicio.html` | Ops | **Parcial.** Cifras: Personas activas, Avance %, Completaron mes, Fallos 24 h. Acciones: certs, sin progreso, webhook sin respuesta, plantillas PENDING, módulos borrador. | — | Media. | Fallos mezclan WA SENT + `MetaWebhookEvento` error (tooltip sí lo dice). | **Dejar** lógica; glosario en Manual; **no** mezclar con `panel_snapshot`. |
| **Tarjetas de línea** (estado/calidad Graph async) | Ops / SRE | **Sí** por línea configurada. | En Inicio. | Baja. | OPS: historial no separa línea → «aproximado». | **Dejar.** |
| **Header «Twilio demo · $»** | Ops | **No.** Meta es canal producto; Twilio es demo/aula. | — | Baja. | OPS confusión de canal. | **P0 renombrar** copy a Meta-first (ver abajo). |
| **`eki_panel_exec.html` + `panel_snapshot.py`** | Ninguno en ruta viva | **Huérfano.** Inicio real no lo incluye (`index.html` → `eki_inicio.html`). Snapshot tiene Activos / Sin progreso / Fallos + cola CampanaMeta + KPIs + mapa + ecosistema. | No. | Alta si se usara. | OPS: dos verdades de «Inicio»; Fallos apunta a `whatsapplog/?codigo_twilio=fallos` (Twilio). | **Esconder** del canon vivo; **acción nueva (R6):** o cablear una sola fuente o archivar panel_exec; no mezclar en este slice. |
| **Gap plan padrón** (duplicados, latencia cola, `INCIERTO`) | Ops escala | **Ausente** en Inicio vivo. | No. | — | OPS ciego ante bandeja/outbox. | **Acción nueva (A6/Entregas):** tres cifras cuando flags tengan superficie; hasta entonces documentar «Sin dato / no aplica». |
| **Atajo superior Inicio** | Ops | **Sí.** | 1. | — | — | **Dejar.** |
| **Atajo Analítica / Centro de Éxito** | Ops / Data | **Parcial** vs Inicio (mismo mental model «números»). | 1. | Alta dashboard. | Confundir retención con conservación. | **Dejar** fuera A1; B0. |
| **Operación → Conversaciones** | Ops soporte | **Sí** inbox. | 1. | Alta (lista + hilo PII). | **PII** tel/nombre; no es auditoría completa. | **Dejar**; copy «Inbox WhatsApp» vs WhatsappLog. |
| **Inbox** `conversaciones_service` | Ops | **Sí.** Filtro org / estudiante / tel / q. | 1–2. | Alta. | PII; EnvioLog mezclado en servicio. | **Dejar**; no export masivo desde inbox. |
| **WhatsappLog** (fuera menú) | Ops / SRE | **Parcial** «auditoría». | Ctrl+K / URL. | Alta. | PII + volumen. | **Dejar** fuera sidebar (A0/A4); triage en paleta. |
| **Chat de prueba** `/admin/…` en `admin_panel.py` | Ing | **No** en sidebar. | URL. | Baja. | Usa `print`; escribe WhatsappLog test. | **Esconder**; no promover en Inicio. |
| **Ctrl+K conversacion/inbox** | Ops | **Sí** (paleta). | 1–2. | — | PII en títulos. | **Dejar.** |

## Archivos grandes (R6)

| Artefacto | ~líneas | Decisión |
|---|---:|---|
| `core/views/admin_panel.py` | ~990 | **Partir al tocar:** `conversaciones_view` + chat prueba fuera del monolito de panel. |
| `core/admin_vistas/panel_snapshot.py` | ~567 | **Partir o retirar** al decidir una sola fuente de Inicio. |
| `core/admin/home_data.py` | ~567 | **Dejar** como fuente viva; extraer Graph línea si crece. |
| `core/analitica/conversaciones_service.py` | ~238 | **Dejar** hasta crecer. |

## Hallazgos que bloquean confianza

1. **Dos Inicios en código:** vivo (`home_data` + `eki_inicio`) vs legado/paralelo (`panel_snapshot` + `eki_panel_exec`) sin cable al index.
2. **Copy Twilio** en el saludo del Inicio contradice Meta-first.
3. **Sin Entregas** ni cifras de duplicados / latencia / `INCIERTO` aunque el plan de padrón las pedía para Inicio.
4. **Conversaciones ≠ WhatsappLog:** riesgo de usar el inbox como única verdad de fallos Meta.

## Decisiones P0

| # | Decisión | Tipo | Por qué |
|---|---|---|---|
| **P0-1** | Copy header Inicio: Meta primero; Twilio explícito como demo. | Renombrar | Ops lee «Twilio» como canal del turno. |
| **P0-2** | Canon documentado: Inicio = solo `home_data` / `eki_inicio`; `eki_panel_exec` no es producción hasta unificar. | Doc | Evita R6 en el archivo muerto. |
| **P0-3** | Superficie Entregas + 3 cifras padrón → A6 / Mensajería (no inventar números con flags off). | Acción diferida | Flags bandeja/outbox off; cifra mentirosa es peor. |

## Criterio de listo A1

- [x] Tabla Inicio + Conversaciones + atajos + huérfanos panel_exec.
- [x] Top 3 P0 documentados.
- [x] R6 al tocar anotado.

## Pasa a

- **Dev:** P0-1 copy en `eki_inicio.html` (este slice).
- **A6 / Mensajería:** Entregas + métricas cola cuando haya UI.
- **R6:** unificar o archivar `panel_snapshot` / `eki_panel_exec` en commit aparte.
- **QA:** smoke `/admin/` saludo Meta-first; `/admin/conversaciones/` abre inbox.
