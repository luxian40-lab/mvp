# Informe B4 — Tenancy analítica (portal)

**Rama:** `slice/admin-b4-tenancy`  
**Gate:** un cliente no ve al otro (marcadores `ZZB-`, tests bloqueantes en CI).  
**Veredicto Sec:** `SEC_PASS` (aislamiento analítica sin IDOR de curso/grupo ajeno en queries).

## Alcance

Superficie portal de **métricas, analítica, retención, cobertura, gamificación, exports Excel/CSV** y hub **eki_ops** (multi-org solo rol `eki_ops`).

No incluye: fórmulas B2, rediseño templates B3, Aprende/Studio salvo rutas ya cubiertas por `tests_tenant_isolation.py`.

## Matriz endpoint × riesgo × mitigación

| Endpoint | Riesgo cross-tenant | Mitigación |
| --- | --- | --- |
| `GET /portal/metricas/` | `?curso` / `?grupo` de otra org filtrarían cohorte ajena | Vista: `_filtros_portal_cursos_grupos` + drop IDs ajenos; servicio `calcular_metricas_empresa` sanea vía `filtros_curso_grupo_org` |
| `GET /portal/retencion/` | Igual con embudo | `_curso_filtro_portal` + grupos scoped; `analitica_retencion_portal(org, …)` |
| `POST /portal/retencion/agente/` | Contexto LLM con datos B | Body/GET saneados; test con LLM mock |
| `GET /portal/analitica/` (+ secciones) | KPIs/NPS de otra org | Servicios reciben `org`; sin param org en query |
| `GET /portal/analitica/nps/` | Listado notas B | `NotaCierreCurso.objects.filter(estudiante__cliente=org)` |
| `GET /portal/analitica/cursos/` | Tabla cursos B | `metricas_cursos(org)` |
| `GET /portal/analitica/cursos/<id>/` | Inscritos B | `curso_de_la_org` → **404** si curso ajeno |
| `GET /portal/cursos/<id>/flujo/` | Estructura curso B | `scoped_to_org` → **404** (antes 302 a lista; corregido B4) |
| `POST /portal/cursos/<id>/modulos/agregar/` | Crear módulo en curso B | `scoped_to_org` → **404** si curso ajeno |
| `GET /portal/gamificacion/` | Ranking con `?curso` ajeno | `filtros_curso_grupo_org` + `ranking_portal` |
| `GET /portal/cobertura/datos.json` | Mapa con curso ajeno | `estudiantes_cobertura_queryset` sanea `curso_id` |
| `GET /portal/certificados/?export=csv` | CSV certificados B | QS base `estudiante__cliente=org`; curso drop |
| `GET /portal/estudiantes/exportar/*` | Excel con filas B | `validar_filtros_export` → `filtros_curso_grupo_org` |
| `GET /portal/gei/exportar/` | Fichas B | `parse_filtros_gei` + queryset org |
| `GET /portal/nat/ops/exportar/` | Ops Nat otra org | `reporte_ops_nat(org)` |
| `GET /portal/ops/*` | Métricas multi-org | `@requiere_eki_ops`; clientes redirigen / 403 JSON |
| `GET /portal/reportes/` | Solo enlaces | Render org-scoped; exports heredan filtros |

## Cambio B4 (defensa en profundidad)

**`portal.tenancy.filtros_curso_grupo_org`**: única función para validar `curso`/`grupo` en query (solo cursos `cliente_id=org` y grupos activos de la org).

Consumidores nuevos/actualizados:

- `portal.exports.validar_filtros_export`
- `portal.metricas_ejecutivas._filtros_base`
- `core.analitica.metricas_empresa.calcular_metricas_empresa` (cuando hay `cliente_id`)
- `portal.ranking_portal`
- `portal.cobertura_geo.estudiantes_cobertura_queryset`
- `portal.views.portal_gamificacion`

## Tests (gate)

| Suite | Qué cubre |
| --- | --- |
| `portal/tests_tenant_isolation.py` | Recorrido todas las rutas portal; exports; analítica con `?curso/?grupo` B; NPS fixture B; eki_ops denegado; agente retención JSON |
| `portal/tests_tenancy.py` | Unidad `filtros_curso_grupo_org` |

Correr (Docker `eki-test-pg` en **5433**):

```powershell
$env:POSTGRES_HOST='localhost'; $env:POSTGRES_PORT='5433'
python -m pytest portal/tests_tenant_isolation.py portal/tests_tenancy.py -v
python manage.py check
```

## Hallazgos

Ningún IDOR abierto en la auditoría B4 tras saneo en capa servicio. Riesgo residual **Low**: vistas que ya filtraban en boundary; el saneo en servicio cubre llamadas futuras sin duplicar lógica en cada vista.

## Criterio de cierre

- [x] Matriz endpoint documentada  
- [x] Filtro obligatorio curso/grupo centralizado  
- [x] Tests analítica + tenancy unidad  
- [x] `SEC_PASS` tenancy analítica  