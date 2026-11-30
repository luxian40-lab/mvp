# Informe A0 — Inventario del admin Unfold (sidebar real)

Fecha: 30 de noviembre de 2026. Fuente: `mvp_project/unfold_admin.py` (`show_all_applications: False`).
Solo documentación; no cambia código ni rutas.

## 1. Sidebar visible (6 grupos)

| Grupo | Ítem | Destino | Dueño sugerido | Slice |
|---|---|---|---|---|
| **Operación** | Inicio | `admin:index` | Ops diario | A1 |
| **Operación** | Conversaciones | `/admin/conversaciones/` | Ops diario | A1 |
| **Personas** | Estudiantes | `core_estudiante_changelist` | Ops / CS | A2 |
| **Personas** | Grupos | `core_grupoestudiantes_changelist` | Ops / CS | A2 |
| **Personas** | Organizaciones | `core_cliente_changelist` | Ops / Comercial | A5 |
| **Mensajería** | Líneas | `/admin/lineas/` | Ops / Ing | A4 |
| **Mensajería** | Campañas | `core_campanameta_changelist` | Ops / Growth | A4 |
| **Mensajería** | Plantillas Meta | `core_plantillameta_changelist` | Ops / Growth | A4 |
| **Mensajería** | Avisos de módulo | `core_avisomodulodisponible_changelist` | Ops | A4 |
| **Mensajería** | Recordatorios de curso | `core_recordatoriocurso_changelist` | Ops | A4 |
| **Contenido** | Cursos | `core_curso_changelist` | Contenido | A3 |
| **Contenido** | Módulos | `core_modulo_changelist` | Contenido | A3 |
| **Contenido** | Conocimiento de agentes | `core_conocimientoagente_changelist` | Contenido / Nat | A3 |
| **Contenido** | Fichas del negocio | `core_fichanegocio_changelist` | Ops / Nat | A3 |
| **Contenido** | Derivaciones de asesoría | `core_derivacionasesoria_changelist` | Ops / Nat | A3 |
| **Contenido** | Bandeja de revisión | `core_preguntanoresuelta` (changelist) | Contenido / Ops | A3 |
| **Contenido** | Laboratorio | `/admin/laboratorio/` | Ing / Contenido | A3 |
| **Medir** | Analítica | `/admin/dashboard/` | Data / Ops | B0–B3 |
| **Medir** | GEI | `/admin/gei/panel/` | Data / Ops | A6 |
| **Sistema** | Infraestructura | `/admin/infra/` | SRE / Ing | A6 |

## 2. Accesos rápidos superiores (tabs/atajos)

Inicio, Analítica (`/admin/dashboard/`), Centro de Éxito (`/admin/dashboard/?tab=retencion`), Conversaciones, Cursos, Curso nuevo (`/admin/curso-nuevo/`), Campañas (Twilio legado `core_campana_changelist` — **Ojo:** en sidebar es `core_campanameta_changelist`), Studio, Aprende, Manual (`/admin/instrucciones/`).

## 3. Pantallas / modelos fuera del sidebar (huérfanos a decidir en A1–A6)

- **Entregas (bandeja FIFO + outbox)** — previsto en Mensajería (A4).
- `EventOutbox`, `SenalTerritorial`, `AlertaTerritorial` — Medir / calibración territorio (A6 / Bloque 8).
- `AuditLog` (certificados) — Certificados / auditoría (A5).
- `WhatsappLog` — fuera del menú a propósito (retención/volumen); acceso solo por búsqueda/soporte (A4).
- Pantallas custom: `/admin/cobertura/`, `/admin/ai-ops/eventos/`, `/admin/retencion/` (abandono de estudiantes, no conservación de datos).

## 4. Hallazgo inmediato de A0

1. El atajo superior «Campañas» apunta a `core_campana_changelist` (Twilio legado) mientras el sidebar apunta a `core_campanameta_changelist` (Meta). Alinear en **A4**.
2. `admin/cursos.py` (~3.400 líneas) y `admin/estudiantes.py` (~2.700 líneas) se parten solo al tocar **A3** y **A2** respectivamente.
