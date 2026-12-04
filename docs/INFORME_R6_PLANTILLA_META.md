# Informe R6 — `plantilla_meta_admin.py`

Fecha: 3 de diciembre de 2026.  
Worktree: `C:\Users\luxia\eki_wt\r6_plantilla`.  
Rama: `slice/r6-plantilla-meta-extract` (tip `origin/main` `fc036905` al abrir).  
Canon: `docs/INFORME_A4_ADMIN_MENSAJERIA.md` («partir al tocar: editor vs listado/sync»).

## Alcance

Solo movimiento de código admin de Plantillas Meta. **Sin** cambios en `core/canal/meta_waba.py`, envío Graph, sync de catálogo ni webhook.

## Líneas

| Archivo | Antes | Después |
| --- | ---: | ---: |
| `core/admin/plantilla_meta_admin.py` | 824 | 581 |
| `core/admin/plantilla_meta_admin_sync.py` | — | 11 |
| `core/admin/plantilla_meta_admin_listado.py` | — | 119 |
| `core/admin/plantilla_meta_admin_inlines.py` | — | 52 |
| `core/admin/plantilla_meta_admin_forms.py` | — | 103 |
| **Total módulos plantilla admin** | 824 | 866 |

El total sube por imports/docstrings en módulos nuevos; el `ModelAdmin` + editor quedan en un solo archivo más acotado.

## Commits (un extracto cada uno)

1. `plantilla_meta_admin_sync.py` — `texto_resumen_sincronizacion` (mensaje tras «Traer de Meta»).
2. `plantilla_meta_admin_listado.py` — filtros `PlantillaVistaFilter` / `PlantillaLineaFilter`, `tabs_plantilla_meta`, `ESTADO_LABEL`.
3. `plantilla_meta_admin_inlines.py` — `CampanasDePlantillaInline`, `TarjetaPlantillaMetaInline`.
4. `plantilla_meta_admin_forms.py` — `PlantillaMetaAdminForm`, `EnviarPruebaPlantillaForm`; reexport vía `plantilla_meta_admin` (`__all__`, tests `tests_campana_linea`).

## Contratos de import

- `core/admin/unfold_tabs.py` sigue importando `tabs_plantilla_meta` desde `plantilla_meta_admin`.
- `core/admin/campana_meta.py` registra side-effect `PlantillaMetaAdmin` desde `plantilla_meta_admin`.
- `core/tests_campana_linea.py` importa `PlantillaMetaAdminForm` desde `plantilla_meta_admin`.

## Candidatos futuros (no extraídos — más riesgo)

| Bloque | Líneas aprox. | Nota |
| --- | --- | --- |
| Acciones Unfold (`traer_de_meta`, `enviar_a_aprobacion`, `sincronizar_*`, `enviar_prueba`, `usar_en_campana`, `duplicar`) | ~150 | Métodos del `ModelAdmin`; mover exige mixin + cuidado con `get_object` y URLs de diálogo. |
| `_editor` / `escribir_view` / URLs custom | ~200 | Núcleo del asistente; depende de templates y POST `accion`. |
| Columnas `col_*` del changelist | ~70 | Podrían ir a mixin de listado en un slice posterior. |
| `_campanas_de`, `_tarjetas`, `_vista_otro` | ~80 | UI del editor; acoplado a `render` del asistente. |

API Meta real permanece en `core/canal/meta_waba.py`; el admin solo llama esas funciones (sin moverlas en R6).

## Gates (3-dic-2026, worktree R6)

`DJANGO_SETTINGS_MODULE=mvp_project.settings_test`, venv `C:\Users\luxia\eki_venv311`:

| Gate | Resultado |
| --- | --- |
| `manage.py check` | OK (0 issues) |
| `makemigrations --check --dry-run` | **Drift conocido** `0219_alter_plantillameta_tipo` (ignorado) |
| `test core.tests.test_admin_plantillas core.tests_campana_linea --keepdb` | **22 tests OK** |

## Fuera de alcance (ownership)

No se tocó: `campanas.py`, `campana_meta.py`, `admin_panel.py`, portal, webhook.