# Informe A2 — Admin Estudiantes / grupos / importar

Fecha: 1 de diciembre de 2026. Worktree `C:\Users\luxia\eki_wt\t2_t6_m1`, rama `slice/t2-t6-m1`, tip `origin/main` (`b35e8955`).  
Fuentes: `mvp_project/unfold_admin.py`, `docs/INFORME_A0_INVENTARIO_ADMIN.md`, `docs/PLAN_ADMIN_UNFOLD_CLARIDAD.md`, `core/admin/estudiantes.py`, `core/admin/grupos.py`, `core/admin_vistas/admin_command_search.py`, `core/urls/admin_urls.py`.  
**Solo documentación.** No cambia código ni rutas.

## Alcance

Corte **Admin A2** del plan de estabilización (§ Admin + analítica): todo lo que Ops/CS usa para **alta, lista, importación, cohortes y envíos puntuales** desde Personas y pantallas relacionadas visibles sin catálogo Django (`show_all_applications: False`).

## Tabla por ítem

Leyenda **flujo 3 clics**: ¿llega la tarea frecuente en ≤3 clics desde el sidebar Personas?  
Leyenda **densidad**: Baja / Media / Alta (columnas, scroll, badges).  
Leyenda **riesgo**: PII (datos personales), WA (mensaje WhatsApp), DEL (borrado masivo).

| Ítem (menú / pantalla / acción) | Quién lo usa | Nombre claro (sí/no + propuesta) | Flujo 3 clics | Densidad | Riesgo equipo | Decisión |
|---|---|---|---|---|---|---|
| **Personas → Estudiantes** (lista CRM) | Ops / CS diario | **Parcial.** «Estudiantes» está bien; columnas CRM (`crm_estado_chat_espejo`, `crm_estados_linea`) piden glosario. Propuesta menú: igual; propuesta columnas: «Estado chat (espejo)», «Estado por línea», «Última actividad». | Sí (1 clic). Importar = +1 botón superior. | **Alta:** 8 columnas + barra `estudiante_crm_barra.html` + filtros con submit. | PII en listado; exports masivos. | **Dejar** nombre menú; **renombrar** solo etiquetas de columna en slice código; reducir a ≤6 columnas operativas al partir archivo. |
| **Estudiantes → Añadir** (alta unitaria) | Ops onboarding | **Sí** con formulario clásico. Con `ADMIN_ESTUDIANTE_ALTA_V2` (apagado por defecto) cambia fieldsets vía `estudiante_alta.py`. | Sí: Personas → Estudiantes → Añadir. | Media (fieldsets colapsan perfil). | PII; inscripción curso puede duplicar progreso si se repite. | **Dejar**; documentar en manual qué flag activa alta v2; no prender flag en A2 doc-only. |
| **Estudiantes → Ficha** (change) | Ops / CS | **Parcial.** Mezcla identidad, inscripción, inline módulos habilitados, pestañas CRM en plantilla custom. | 2 clics desde lista (fila CRM). | Media-alta en ficha larga. | PII; editar `estado_chat` espejo (confusión E4, `PLAN_ADMIN_UNFOLD_CLARIDAD` slice 3 ya etiquetó listado). | **Dejar** flujo; **acción nueva** (slice 3 hecho en listado): mantener espejo solo lectura en ficha si aún editable. |
| **Acciones fila:** Abrir chat / Diagnosticar / Añadir nota | Ops soporte | **Sí** (verbos claros). | +1 clic en fila. | Baja. | PII en diagnóstico; notas internas. | **Dejar.** |
| **Acción superior:** Importar varios desde Excel (`importar-excel`) | Ops altas masivas | **Sí.** Mismo destino que botón plantilla changelist. | Sí: Estudiantes → Importar Excel. | Media en pantalla import. | PII masiva; filas erróneas en BD; inscripción curso según columna Excel. | **Dejar**; **acción nueva:** atajo Ctrl+K «importar estudiantes» (hoy no está en paleta). |
| **Pantalla** `/admin/core/estudiante/importar/` (+ alias `/admin/importar-estudiantes/`) | Ops | **Sí** título «Importar Estudiantes desde Excel». Dos implementaciones: legacy en `estudiantes.py` vs `estudiante_importar_v2` si alta v2. | Sí vía lista. | Media. | PII; duplicados por cédula/tel. | **Dejar** una sola UX al prender v2; hasta entonces **renombrar** en manual: «importar ≠ prospectos B2B». |
| **Exportar plantilla** (`exportar-plantilla`) | Ops | **Sí.** | 3 clics con importar. | Baja. | Ninguno. | **Dejar.** |
| **Acciones masivas — datos:** Asignar a grupo / cliente / inscribir curso / exportar | Ops | **Parcial.** «Escoger cliente (asignación masiva)» es claro; «Asignar a un grupo» OK. | 4+ (marcar + acción). | Media (formularios intersticiales). | PII en exports; inscripción masiva. | **Dejar**; confirmación ya existe en varias. |
| **Acciones masivas — WA:** Megáfono / Anuncio grupal / Invitar a grupo WA | Ops / Growth puntual | **No** para campo. «Megáfono» y «difusión Twilio» no dicen Meta vs template. Megáfono valida ventana 24 h con campos **`WhatsappLog` incorrectos** (`tipo_mensaje`/`timestamp` vs `tipo`/`fecha` — ver `docs/auditoria_envios/03_hallazgos.md`). | 4+. | Media. | **WA alto**; PII en preview; riesgo bloqueo Meta. | **P0 renombrar** a «Mensaje libre (ventana 24 h)» y «Plantilla Twilio (legado)»; **acción nueva:** arreglar consulta ventana antes de confiar; mover al final del menú Acciones (ya parcialmente). |
| **Eliminar estudiantes (seguro)** | Ops raro | **Engañoso.** «Seguro» sugiere confirmación; ejecuta borrado directo sin pantalla intermedia (igual que delete admin). | 4+. | Baja. | **DEL alto** + PII + cascadas. | **P0 acción nueva:** pantalla de confirmación con conteo y tecleo «ELIMINAR»; hasta entonces **renombrar** a «Eliminar seleccionados (irreversible)». |
| **Personas → Grupos** (cohortes) | Ops / CS | **Parcial.** «Grupos» ambiguo (¿WA comunitario?). Propuesta: **«Grupos de estudiantes (cohortes)»**. | Sí (1 clic). | **Alta:** 7 columnas HTML, emojis, enlaces WA. | PII indirecta (conteos); enlaces a modelos huérfanos. | **Renombrar** ítem sidebar en slice menú (A1/A4); **dejar** lógica. |
| **Grupos → Ficha / Añadir** | Ops | **Sí** en fieldsets (plan línea Meta por grupo). Emoji por radio es denso pero reconocible. | 2–3 clics. | Media. | Config agentes apagados por grupo afecta menú WA. | **Dejar.** |
| **Grupos → Gestionar miembros** | Ops cohortes | **Sí** (título explícito). Lista + Excel cédula/tel. | Sí: Grupos → Gestionar → pegar/subir. | Media. | PII en textarea Excel; quitar miembros sin confirm fuerte. | **Dejar**; **acción nueva:** confirmar «Quitar» si >N filas. |
| **Grupos — acciones:** Crear grupo WA / Enviar invitaciones | Ops legacy WA | **No.** Redirigen a changelist/add huérfanos sin contexto del grupo. | 4+ vía acción masiva. | Baja. | WA. | **Esconder** acciones hasta link con `?grupo=` o integrar en ficha; baja prioridad vs Meta 1:1. |
| **Enlaces desde Grupo:** Grupos WhatsApp / Invitaciones (`GrupoWhatsApp`, `InvitacionGrupo`) | Ops raro | **No** (modelos fuera del sidebar). | Solo desde fila grupo. | Media en changelist huérfano. | WA. | **Esconder** del flujo principal A2; **acción nueva** en A4 Mensajería o tooltip «solo legado comunitario». |
| **Importar prospectos B2B** `/admin/importar-prospectos/` | Growth / Comercial | **Sí** en pantalla; **no** en sidebar. Confusión con importar estudiantes. | No (URL/manual/proxy). | Baja. | PII comercial; no crea `Estudiante`. | **Esconder** de docs estudiantes; **renombrar** atajo manual «Importar leads B2B»; enlace solo desde ProspectoB2B. |
| **ProspectoB2B** (changelist proxy, app `agents_commercial`) | Growth | **Sí** en modelo; fuera de Personas. | No en sidebar. | Media. | PII; acción enviar campaña B2B. | **Dejar** fuera de A2 menú; no mezclar con Estudiantes. |
| **Push recordatorios** `/admin/push-estudiantes/` (Ctrl+K «push») | Ops reenganche | **Sí** en paleta. Nombre «Push recordatorios» claro. | 2 clics con Ctrl+K. | Media (página custom). | WA masivo controlado. | **Dejar**; **acción nueva:** entrada en Manual §Estudiantes. |
| **Drip por estudiante** `/admin/drip-estudiantes/` | Ops contenido | **Parcial.** «Drip» es jerga. Propuesta: «Secuencia por estudiante». | No (URL/doc). | Media. | WA. | **Renombrar** en paleta/manual; **dejar** ruta. |
| **Centro de Éxito / retención** `/admin/dashboard/?tab=retencion`, `/admin/retencion/` | Ops / Data | **Parcial** (A0: no confundir con conservación de datos). Relacionado con cohortes en riesgo. | 1 clic tab superior. | Alta en dashboard. | PII agregada. | **Dejar** fuera del menú Personas; cross-link en informe B0. |
| **Mapa cobertura** `/admin/cobertura/` (Ctrl+K) | Ops / Data | **Sí** descripción paleta. | Paleta. | Media. | PII geo. | **Dejar** atajo. |
| **Ctrl+K → modelo Estudiante** | Ops | **Sí** búsqueda por nombre/tel/cédula. | 1–2. | Baja. | PII en títulos resultados. | **Dejar**; **acción nueva:** añadir `GrupoEstudiantes` e importar. |
| **EnvioProgramado** (admin en `grupos.py`, huérfano) | Ops programados | **Parcial** (emoji en fieldsets). | No sidebar. | Media. | WA programado. | **Esconder** hasta A4 o enlace desde Campañas Meta. |
| **ProgresoEstudiante** (admin en `cursos.py`, huérfano) | Ops soporte | **No** para self-service. | URL directa. | Alta. | PII + edición progreso. | **Esconder**; acceder desde ficha curso/estudiante. |

## Archivo monolítico (regla R6)

| Artefacto | Medida (dic 2026) | Decisión |
|---|---|---|
| `core/admin/estudiantes.py` | **~2 723 líneas** en tip `b35e8955` (A0 citaba ~2 700) | **Partir al tocar (R6):** mover sin reescribir — p. ej. `estudiante_importar.py`, `estudiante_acciones_wa.py`, CRM display — **un extracción por commit**, tests verdes. **No reescritura ni refactor de comportamiento en el commit checklist A2.** |
| `core/admin/grupos.py` | ~730 líneas (incl. PQRS, EnvioProgramado, GrupoWhatsApp) | **Partir al tocar** en el mismo slice que se edite grupos; no mezclar con extracciones de estudiantes en un commit. |

## Hallazgos que bloquean confianza (solo UX/ops)

1. **Megáfono:** la UI advierte ventana 24 h pero la consulta a `WhatsappLog` puede no reflejar interacciones reales (campos legacy). Ops puede creer que «inactivos» están bien cuando no lo están.
2. **Dos importadores:** estudiantes (campesinos) vs prospectos B2B comparten idioma «importar» en URLs y manual parcial.
3. **Lista estudiantes:** 8 columnas rompen el principio ≤6 (`eki-ux`); en 1366px exige scroll horizontal.
4. **Grupos:** el mismo término cubre cohorte pedagógica, plan Meta por grupo y enlaces a WA comunitario legado.

## Decisiones P0 (prioridad producto)

| # | Decisión | Tipo | Por qué P0 |
|---|---|---|---|
| **P0-1** | Confirmación explícita antes de **eliminar estudiantes masivo**; renombrar acción mientras tanto. | Acción nueva + renombrar | Borrado irreversible sin fricción; alto impacto datos y soporte. |
| **P0-2** | **No confiar en Megáfono** para clasificar activos/inactivos hasta corregir consulta `WhatsappLog`; renombrar acciones WA. | Acción nueva + renombrar | Riesgo envío fuera de ventana Meta y copy engañoso. |
| **P0-3** | Al primer cambio de código en A2, **partir `core/admin/estudiantes.py` (R6)** empezando por importación y acciones WA, no por el listado CRM entero. | Partir archivo | Mantenibilidad y riesgo de regresión en la pantalla más usada de Personas. |

## Qué no tocar en A2 (doc)

- Código Python, plantillas, `unfold_admin.py`, flags (`ADMIN_ESTUDIANTE_ALTA_V2`, E4 espejo).
- Portal, Aprende, motor conversación, webhooks.
- Deploy y push.

## Criterio de listo (checklist A2 doc)

- [x] Tabla por ítem menú Estudiantes/grupos/importar y related visibles.
- [x] Decisión explícita **partir `estudiantes.py` al tocar (R6)**, sin reescritura hoy.
- [x] Top 3 decisiones P0 documentadas.

## Pasa a

- **Dev:** P0-1, P0-2, extracciones R6 cuando el usuario diga «continúa» con slice código A2.
- **PM:** alinear manual `/admin/instrucciones/` con import estudiantes vs B2B.
- **QA:** casos megáfono + eliminar masivo + import Excel columna Curso.