# Informe R6 — portal campañas extract

Fecha: 2026-12-06
Rama: `slice/r6-portal-campanas` (sobre `slice/r6-portal-gei`)

## Qué

Movimiento puro de `campanas_lista` y `campana_detalle` desde `portal/views.py` a `portal/views_campanas.py`.

- `urls.py` apunta a `views_campanas` para `campanas/` y `campanas/<id>/`.
- `views.py` reexporta ambas vistas al final (mismo patrón que `views_gei`).
- Se quitan imports que quedaron sin uso en `views.py` (`CampanaUnica`, `RespuestaCampanaUnica`, `destinatarios_efectivos_qs`).

## Gates

- `manage.py check` sin issues.
- Tests `portal.tests`, `portal.tests_gei_sandbox`, `portal.tests_tenant_isolation`, `portal.tests_portal_config`: 47 OK, 1 fallo preexistente en main (`PortalCertificadosFlujoTests.test_flujo_no_expone_curso_otra_org`, 404 != 302, reproducido en `3e7104a2`).

## Fuera de alcance

- Sin cambio de plantillas, permisos ni lógica de conteo.
- `META_CAMPANAS_V2` no se toca.
