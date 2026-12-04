# Informe R6 — `campana_meta.py`

**Corte:** R6 admin Mensajería (Campañas Meta)  
**Fecha:** 4 de diciembre de 2026  
**Rama:** `slice/r6-campana-meta-extract`  
**Worktree:** `eki_wt/r6_campana_meta`

## Líneas

| Archivo | Líneas |
|---------|-------:|
| `campana_meta.py` (antes ~810) | ~590 |
| `campana_meta_forms.py` | ~135 |
| `campana_meta_tabs.py` | ~33 |

## Commits (solo movimiento)

1. Formularios / filtros → `campana_meta_forms.py`
2. Pestañas Unfold `tabs_campana_meta` → `campana_meta_tabs.py`
3. Este informe

## Gates

- `manage.py check` OK
- `makemigrations --check`: drift conocido `0219_alter_plantillameta_tipo` (ignorado)
- Tests área campañas Meta según corrida en la rama

## Candidatos no extraídos (oleada siguiente)

- Vistas `audiencia` / `lista` / `enviar` / `confirmar` dentro de `CampanaMetaAdmin` (JS + acciones WA; alto riesgo si se mezclan con comportamiento)
- Helpers `_guardar_audiencia` / `_ids` (se pueden mover con la vista audiencia)

Sin merge a `main` ni deploy en este informe.
