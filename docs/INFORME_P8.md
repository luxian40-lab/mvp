# Informe P8-d / P8-f (slice documentación y fronteras)

Rama: `slice/p8-docs-fronteras`. Base: `e93a9b30`. Alcance: `docs/RUNBOOK.md`, correcciones acotadas en `docs/GUIA_PLATAFORMA_EKI.md`, contrato `import-linter` + CI informativo. **No** se editó `docs/PLAN_P4_A_P8_EKI.md` ni `docs/PLAN_ESCALABILIDAD_EKI.md`.

## P8-d — RUNBOOK

- Creado `docs/RUNBOOK.md` (deploy/rollback `eki-prod-final` vía `scripts/eb_deploy_main.ps1`, anotar versión con `eb status`, worktree limpio, sin `eb setenv` salvo pedido).
- Token Meta: alerta, no reenviar `INCIERTO`, `python manage.py meta_token_reset`.
- Campañas pausadas: Pausar/Reanudar / `campana_reanudar`; nunca reenviar `INCIERTO`.
- Colas Celery: `/admin/infra/`, `/health/deep/` (staff/token).
- RDS: snapshot → instancia temporal; no `eb clone` productivo.
- Rotación procedural `SECRET_KEY`, `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET`.
- Contactos por rol (EB, System User Meta, AWS, producto).

## P8-d — Guía (`GUIA_PLATAFORMA_EKI.md`)

### Frases corregidas

| Ubicación | Antes (resumen) | Después (resumen) |
|-----------|-----------------|-------------------|
| §2.1 Stack | Django 4.x; Twilio principal / Meta opcional | Django 5.2; Meta principal, Twilio demo/HSM |
| §10.3 Centro de Éxito | Reenganche WA Celery 09:00 | Riesgo sin beat 09:00 |
| §11.5 Inicio admin | `core/views_admin_panel.py` | `core/views/admin_panel.py` + `core/admin_vistas/views_admin_panel.py` |
| §15.4 Automatizaciones | Reenganche inactivos 09:00 WA real | Sin beat hasta `REENGANCHE_INACTIVOS_ENABLED` |
| §15.5 Implementación | `reenganche_inactivos_diario` envía WA | `detectar_estudiantes_inactivos`; sin tarea en beat |
| §15.6 telemetría | `recordatorio_enviado` drip e inactivos | Solo drip hasta beat futuro |
| §16.1 variables | Lista reenganche como activo | Aclara LIMITE/COOLDOWN en settings; sin `REENGANCHE_INACTIVOS_ENABLED` ni 09:00 |
| §22 glosario Centro de Éxito | + reenganche WA inactivos | Retención sin envío automático inactivos |
| Apéndice A Unfold | `core/views_admin_panel.py` | Rutas `core/views/admin_panel.py` y admin_vistas |

### `docs/GUIA_PLATAFORMA_1.md`

Búsqueda de los mismos patrones (09:00 inactivos, `REENGANCHE_INACTIVOS_*` inexistentes, `views_admin_panel.py`, Django ≠ 5.2, Twilio canal principal): **sin hallazgos**; el archivo ya alinea Meta como canal de producto (octubre 2026).

### Ítems del plan §10 cerrados el mismo día

- §9.2: límites del login del aula (P8-b) junto al flujo de código.
- Auditoría §7: se quitó `aprende/catalogo_service.py` (el archivo no existe). §13: dominio `studio`.
- Guía §25.2 y §25.6: firma Meta, topes del aula, antiflood y presupuesto de IA.
- Guía §16.5 operación de campañas Meta y §16.6 costos de IA.
- Las frases que decían que no había beat de inactivos a las 09:00 quedaron alineadas con el código: la tarea está y no envía con el flag apagado.

## P8-f — import-linter

- Dependencia: `import-linter==2.17` en `requirements.txt` (Python 3.11).
- Config: `.importlinter` con contrato **forbidden** `core` → no `portal|aprende|studio|formulario`, e **independence** `learning` ↔ `integrations`.
- CI: paso `lint-imports` con `continue-on-error: true` y comentario de paso a obligatorio cuando violaciones = 0.

### Ejecución local (2026-12-07)

```
Analyzed 1441 files, 3811 dependencies.
Contracts: 1 kept, 1 broken.
```

| Contrato | Resultado |
|----------|-----------|
| `learning e integrations sin imports cruzados` | KEPT |
| `core no importa portal, aprende, studio ni formulario` | **BROKEN** |

**Contratos rotos: 1 de 2.** Violaciones principalmente en `core/tests_*` y dos módulos de producción (`core/admin_vistas/dashboard_unificado.py` → `portal`; `core/analitica/metricas_empresa.py` → `portal`). No se refactorizó en este slice.

## Regla de extracción de servicios

**No se extrae un servicio sin una señal medida** (carga incompatible, ciclo de despliegue incompatible, equipo o requisito contractual).