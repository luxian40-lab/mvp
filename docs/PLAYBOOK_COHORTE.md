# Playbook de cohorte

Ensayo solo con el teléfono 3026480629. No se escribe a ningún otro número. Este checklist no prende campañas, reenganche, aviso ni recordatorio.

Se para en el primer paso que no esté listo.

1. **Plantilla.** Mensajería → Plantillas Meta. El aviso usa una plantilla ya aprobada en Meta, creada en el editor (lista, tipo, mensaje). Si no está aprobada, no hay envío.
2. **Grupo.** Personas → Grupos. El grupo del ensayo tiene solo ese teléfono. Si hay más personas, ese grupo no se usa para el ensayo.
3. **Calendario.** El calendario de campañas (`/admin/calendario/`) y el drip de la organización abren el módulo en la fecha prevista. Publicar un curso no mueve a quien ya estudia.
4. **Aviso.** Mensajería → Avisos de módulo. La ficha existe y apunta a esa plantilla y a ese grupo. `EKI_AVISO_MODULO_DISPONIBLE_ENABLED` sigue en false: la tarea no envía.
5. **Recordatorio.** Mensajería → Recordatorios de curso. La ficha existe. `EKI_RECORDATORIO_CURSO_ENABLED` sigue en false: la tarea no envía.

Prender el aviso o el recordatorio, aunque sea para ese teléfono, espera un pedido explícito.
