# Informe R6 — `core/admin/estudiantes.py`

Frente R6 (movimiento sin cambio de comportamiento), patrón A2/R6 cursos y campañas.

## Resumen

| Métrica | Valor |
| --- | --- |
| Rama | `slice/r6-estudiantes-extract` |
| Worktree | `C:\Users\luxia\eki_wt\r6_estudiantes` |
| Base | `origin/main` (`0d3c01f0`) |
| `estudiantes.py` antes | **2575** líneas |
| `estudiantes.py` después | **~1333** líneas (objetivo &lt;1500) |
| Comportamiento | Sin cambio (solo movimiento + re-exports) |

Ya existían (sin tocar en este slice): `estudiante_alta.py`, `estudiante_importar_v2.py`, `estudiante_bienvenida.py`, `estudiantes_crm.py`, `estudiantes_envio_programado.py`.

## Archivos nuevos

| Archivo | Contenido extraído |
| --- | --- |
| `estudiante_plantilla_admin_legacy.py` | `PlantillaAdminDuplicado` (sin `@register`) |
| `estudiantes_form_plan.py` | `EstudianteAdminForm`, `CursoInscribirChoiceField`, plan persona |
| `estudiantes_listado.py` | Etiquetas chat, filtros listado, `resumen_estudiantes`, ventana Meta 24 h |
| `estudiante_acciones_whatsapp.py` | `EstudianteAccionesWhatsappMixin` (megáfono, anuncio, invitación, manual) |
| `estudiante_importar_legacy.py` | `EstudianteImportarLegacyMixin` (`importar_estudiantes_view` Excel v1) |

## Re-exports

`estudiantes.py` re-exporta símbolos que los tests y `grupos.py` / `campanas.py` importan desde `core.admin.estudiantes` (`EstudianteAdminForm`, filtros, `etiqueta_estado_chat`, `EnvioProgramado*`, `PlantillaAdminDuplicado`, etc.).

`EstudianteAdmin` hereda: `EstudianteImportarLegacyMixin`, `EstudianteAccionesWhatsappMixin`, `admin.ModelAdmin`.

## Commits (uno por extracto)

| Mensaje |
| --- |
| `refactor(admin): extraer PlantillaAdminDuplicado legacy (R6 estudiantes).` |
| `refactor(admin): extraer formulario y plan persona (R6 estudiantes).` |
| `refactor(admin): extraer listado y filtros estudiante (R6).` |
| `refactor(admin): extraer acciones WhatsApp masivas mixin (R6).` |
| `refactor(admin): extraer importación Excel legacy mixin (R6).` |
| `fix(admin): indentación mixins R6 estudiantes y total_mensajes.` |

## Gates

| Gate | Resultado |
| --- | --- |
| `python manage.py check` | OK (0 issues) |
| `makemigrations --check --dry-run` | Ver salida local (drift conocido en main si aplica) |
| Tests área estudiantes | `EtiquetaEstadoChatTests`, `ClasificarVentanaMeta24hTests` OK |
| `core.tests_admin_listados_orden.test_estudiante_orden_y_columnas` | **FAIL en main y en rama** (test espera `list_display` sin `crm_estado_chat_espejo` / `crm_estados_linea`; no introducido por R6) |
| Suite completa admin estudiante | Ejecutar con PostgreSQL (`EKI_USE_REMOTE_DB=1`) antes de merge |

## Pendiente en `estudiantes.py` (candidatos, no bloqueante)

- Columnas CRM legacy (`estudiante_celda`, `curso_celda`) y acciones masivas (export Excel pesado, delete seguro, asignar grupo/cliente/curso).
- `changeform_view` / vistas alta v2 (ya delegan en `estudiante_alta.py`).
- Alinear o actualizar test `test_estudiante_orden_y_columnas` con `list_display` actual (commit aparte, no R6 movimiento).

## Tip QA / merge

Tras merge: smoke admin **Estudiantes** — listado CRM, importar Excel (flag v2 off/on), acción megáfono GET (formulario 24 h), una fila change con cursos inscritos.