# Informe A3 — Admin Cursos / módulos / Builder

Fecha: 1 de diciembre de 2026.  
Fuentes: `mvp_project/unfold_admin.py`, `docs/INFORME_A0_INVENTARIO_ADMIN.md`, `docs/PLAN_ADMIN_UNFOLD_CLARIDAD.md`, `core/admin/cursos.py`, `core/urls/admin_urls.py`.  
Solo documentación de pase A3 (gate checklist). Código = commits posteriores, un comportamiento por commit.

## Alcance

Corte **Admin A3** del plan de estabilización (§ Admin + analítica): lo que Contenido/Ops usa para **armar curso, publicar a WhatsApp, Module Builder y superficies satélite de Contenido**.

Fuera de A3 código: webhook, motor de conversación, flags de línea/campaña, portal B2B, Aprende LMS profundo (salvo enlaces desde admin).

## Inventario (menú Contenido + atajos)

| Ítem | Quién | Nombre claro | 3 clics | Densidad | Riesgo equipo | Decisión |
|---|---|---|---|---|---|---|
| **Contenido → Cursos** | Contenido / Ops | **Sí.** Listado org + nombre + experiencia. | Sí. | Media (6 cols OK). | Acciones masivas: publicar módulos, publicar versión, migrar cohorte, copiar a otro cliente, activar/desactivar. | **Dejar**; **P0:** auditar confirmación en `migrar_cohorte` / `copiar_a_*` / `activar|desactivar`. |
| **Contenido → Módulos** | Contenido | **Parcial.** Entrada = índice por curso (no tabla plana); bien. | Sí vía índice o badge borrador. | Media (6 cols). | Publicar WA; envío multimedia; renumerar. | **Dejar**; Builder = camino oficial de edición de pasos. |
| **Module Builder** `/admin/module-builder/<id>/` | Contenido | **Sí** en fila módulo. | 2 clics desde módulos. | Alta (JS). | Flag `EKI_MODULE_BUILDER_BETA`; no prender en A3 doc. | **Dejar**; partir `cursos.py` **no** reescribe Builder. |
| **Atajo Curso nuevo** `/admin/curso-nuevo/` | Contenido | **Sí.** | 1 clic top. | Baja. | Alta incompleta. | **Dejar**; documentar vs changelist «Añadir». |
| **Constructor oficial** (enlace en ficha curso) | Contenido | **Parcial** (flag `EKI_CONSTRUCTOR_CURSOS`). | Desde ficha. | — | Dos constructores (Builder vs oficial). | **Renombrar** en copy: «Constructor bloques (flag)» vs «Module Builder». |
| **Conocimiento de agentes** | Nat / Contenido | **Sí.** | Sí. | Media. | RAG index desde acciones de curso. | **Dejar** en Contenido o mover a Asesoría (slice menú PLAN claridad §1). |
| **Fichas del negocio** | Ops / Nat | **Sí.** | Sí. | Baja. | PII negocio. | **Dejar**; no mezclar con cursos. |
| **Derivaciones de asesoría** | Ops | **Sí.** | Sí. | Media. | Métrica calidad asesor. | **Dejar.** |
| **Bandeja de revisión** | Contenido / Ops | **Parcial** («¿preguntas sin resolver?»). | Sí si permiso. | Media. | Cola humana. | **Renombrar** propuesta: «Preguntas sin respuesta (bandeja)». |
| **Laboratorio** `/admin/laboratorio/` | Ing / Contenido | **Parcial** (sandbox agentes). | Sí si visible. | Alta. | Solo staff con permiso. | **Dejar**; no es camino de producción de curso. |
| **Examen / progreso** (admins en `cursos.py`) | Ops raro | Fuera sidebar. | URL/related. | — | Certificados / export. | **Esconder** del flujo A3; decidir en A5 certificados. |

## Archivo grande

| Archivo | Tamaño (tip A3) | Regla |
|---|---|---|
| `core/admin/cursos.py` | **~1 950 líneas** (R6: activo, publicación, RAG, `ModuloAdmin` fuera) | **Partir al tocar (R6):** un extracto por commit sin reescribir — p. ej. `curso_acciones_rag.py`, `modulo_admin.py` (hechos), exámenes/progreso. **No** mezclar con cambio de comportamiento de publicar. |

## Top riesgos (P0 candidatos)

| # | Decisión | Tipo | Por qué |
|---|---|---|---|
| **P0-1** | Confirmación en acciones peligrosas de curso. **Hecho:** `copiar_a_analytics_pruebas`, `activar_cursos` / `desactivar_cursos`. **OK previo:** `migrar_cohorte`, `copiar_a_otro_cliente` (redirige a `/admin/copiar-curso/`). | Acción / confirmación | Mueve o duplica cohortes; error de ops = datos cruzados entre orgs. |
| **P0-2** | Distinguir en UI **Module Builder** vs **Constructor oficial** vs ficha clásica. | Renombrar / copy | **Hecho en tip:** ficha curso «Constructor oficial (recomendado)»; listado módulo «Builder legado» / Module Builder (legado). Flags siguen apagados. |
| **P0-3** | Al tocar código A3, **partir `cursos.py` (R6)** empezando por acciones de activo/copia. | Partir archivo | **Hecho:** mixins `curso_acciones_activo.py`, `curso_acciones_publicacion.py`, `curso_acciones_rag.py`; `modulo_admin.py` (`ModuloAdmin`). Siguiente: exámenes/progreso u otros bloques aislados. |

## Qué no tocar en A3 (doc)

- Prender `EKI_MODULE_BUILDER_BETA`, `EKI_CONSTRUCTOR_CURSOS`, `EKI_CURSO_VERSIONES`.
- Webhook, líneas, campañas Meta, plantillas (A4).
- Reescritura del JS del Builder.

## Criterio de listo (checklist A3 doc)

- [x] Tabla por ítem Contenido + atajos curso/Builder.
- [x] Decisión **partir `cursos.py` al tocar (R6)**.
- [x] Top 3 P0 documentados.

## Pasa a

- **Dev:** tras merge/deploy del hotfix Portfolio + A2, primer código A3 = P0-1 audit/confirm o R6 extracto al tocar.
- **UX:** copy Module Builder vs Constructor; rename bandeja.
- **QA:** publicar módulo (confirm), migrar cohorte (confirm), Builder smoke P0 si se toca JS.
