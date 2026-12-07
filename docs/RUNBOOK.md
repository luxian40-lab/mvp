# RUNBOOK de operación — eki (producción)

Documento operativo para quien responde incidentes en **Elastic Beanstalk `eki-prod-final`** (región `us-east-2`, Cloudflare al frente). Sin secretos ni teléfonos reales. Complementa `docs/CONTINUAR_EKI.md` y el checklist §11 de `docs/PLAN_P4_A_P8_EKI.md` (no sustituye PR + CI antes de desplegar).

## Contactos (roles, no personas)

| Rol | Responsabilidad |
|-----|-----------------|
| **Operador EB / release** | `eb deploy`, rollback, variables de entorno solo con cambio aprobado, lectura de logs EB |
| **Dueño System User Meta** | Token de WhatsApp Cloud API, rotación en Business Manager, plantillas y calidad del número |
| **Dueño AWS (RDS / S3)** | Snapshots, restore, alarmas de disco y CPU |
| **Dueño producto / campañas** | Decidir pausar o reanudar campañas Meta, no forzar reenvíos ambiguos |

## Desplegar producción

**Precondiciones**

1. Rama **`main`** actualizada y **worktree limpio** (sin módulos sin trackear que el código importe; `git status` limpio en el clon que despliega).
2. CI verde en la PR que ya está en `main`.
3. **No** ejecutar `eb setenv` ni cambiar propiedades de entorno salvo pedido explícito documentado (rollback de código no revierte env).

**Versión de rollback (antes de tocar prod)**

```powershell
eb status eki-prod-final
```

Anotar **`Deployed Version:`** (label de la aplicación en EB). Es la versión para revertir.

**Deploy estándar**

Desde la raíz del repo, con AWS CLI/EB CLI configurados:

```powershell
.\scripts\eb_precheck_main.ps1
.\scripts\eb_deploy_main.ps1
```

El script:

- Ejecuta precheck (salvo `-SkipPrecheck`).
- Etiqueta el bundle como `main-<YYYYMMDD-HHmmss>` (puedes usar `eb deploy eki-prod-final --label main-<tema>-<YYYYMMDD-HHmmss>` si el tema ayuda en el historial).
- Guarda la versión desplegada **antes** del deploy y al terminar imprime el comando de rollback.
- Comprueba `eb health` y smoke `GET /health/` en el CNAME del entorno.
- Si existe `.venv`, corre `scripts/smoke_nat_celery.py --remote eki-prod-final`.

**Post-deploy mínimo**

- `eb health eki-prod-final` → Green.
- Staff: revisar **Inicio** del admin y `/admin/infra/` (chip de salud).
- Anotar label nuevo + label anterior en el registro de release.

## Revertir un deploy (rollback de código)

El rollback de EB **no** deshace migraciones de RDS ni cambios de variables.

```powershell
eb deploy eki-prod-final --version <label_anotado_antes_del_deploy>
```

Tras rollback: mismo smoke `/health/`, revisar logs sin `ImportError` / `NameError`, y flags críticos según el bloque (tabla §11.2 del plan P4–P8).

## Token de WhatsApp (Meta) inválido

**Señales**

- Alerta en **Inicio** del admin y en `/admin/infra/` (bandera de token Meta).
- Log crítico `meta_token_invalido` (sin imprimir el token).
- Envíos Meta y campañas dejan de avanzar; el sistema marca la bandera en Redis.

**Qué hacer**

1. **No** reenviar masivamente destinatarios en estado **`INCIERTO`** (el mensaje pudo haber salido; ver campañas más abajo).
2. Dueño System User Meta: generar token nuevo en Business Manager y actualizar **`WHATSAPP_TOKEN`** en EB (solo con proceso aprobado; no en git).
3. Cuando el token sea válido, quitar la bandera local (no expone el token):

   ```powershell
   python manage.py meta_token_reset
   ```

   Salida esperada: `bandera_token_borrada`.
4. Verificar `/admin/infra/` y un envío de prueba autorizado (teléfono interno de ensayo).
5. Reanudar campañas **pausadas** solo después de confirmar token y preflight.

## Campaña Meta pausada

**Causas típicas**

- Operador: **Pausar** en el panel de la campaña.
- Pausa automática por tasa de fallo (umbrales en settings / plan P4).
- Token inválido (tratar primero la sección anterior).

**Qué hacer**

1. Revisar conteos por estado y por `estado_entrega` en el admin de la campaña.
2. Corregir causa (token, plantilla, opt-in, límites).
3. **Reanudar** con botón **Reanudar** en admin o:

   ```powershell
   python manage.py campana_reanudar <id_campana>
   ```

4. **Nunca** usar “reenviar” o relanzar el lote completo para filas **`INCIERTO`**. Solo reintentar estados explícitamente **reintentables** según el panel (nunca `INCIERTO`).
5. Si hubo pausa por fallos, esperar ventana de observación antes de subir volumen.

## Cola Celery creciendo

Workers en prod: `worker`, `worker_rag`, `beat`. Colas relevantes: **`conversacion`**, **`masivo`**, **`celery`**, **`media_encode`**.

**Dónde mirar (staff)**

| Ruta | Uso |
|------|-----|
| `/admin/infra/` | Profundidad de colas, latido del beat, veredictos de capacidad |
| `/health/deep/` | JSON de salud (solo **staff** Django o token de infra configurado): DB, Redis, colas, antigüedad del mensaje más viejo, bandera token Meta, heartbeat beat |

Si las colas suben y el beat no late (~3 min sin heartbeat en infra): revisar proceso **beat** y **worker** en EB (logs `/var/log/`), no reiniciar a ciegas en horario pico sin anotar versión.

**Acciones escalonadas**

1. Confirmar Redis responde (`PING` en health profundo).
2. Ver si hay campaña masiva activa o pico de conversación; pausar campaña si el producto lo autoriza.
3. Si un worker murió (`kill -9` simulado en ensayo deja `INCIERTO` en campañas): restaurar proceso vía EB; no duplicar envíos.
4. Escalar instancia o separar Redis (Elasticache) según recomendación del panel Infra y `docs/UMBRAL_S3_RDS.md`.

## Restaurar RDS (alto nivel)

**No** usar `eb clone` del entorno de producción como “entorno de prueba”: hereda variables y credenciales de mensajería reales.

**Procedimiento seguro**

1. En RDS: restaurar **snapshot** (o PITR) a una **instancia nueva** (nombre temporal).
2. Apuntar solo un entorno **no productivo** (o local con VPN) con `DATABASE_URL` / host de esa instancia.
3. En ese entorno: **`TWILIO_*`**, **`WHATSAPP_*`**, **`OPENAI_API_KEY`** y similares en valores **falsos** o de sandbox; **no** registrar webhooks de Meta/Twilio hacia ese host.
4. Validar migraciones y smoke funcional; luego **borrar** instancia temporal y entorno de prueba.

Producción sigue en la instancia RDS original salvo decisión explícita de cutover (fuera de este runbook).

## Rotación de llaves (procedimiento, sin valores)

| Secreto | Dónde vive | Notas |
|---------|------------|--------|
| **`SECRET_KEY`** | EB env | Rotación coordina sesiones Django: planificar ventana; usuarios portal pueden tener que volver a iniciar sesión |
| **`WHATSAPP_TOKEN`** | EB env | Business Manager → System User; tras cambio, `meta_token_reset` si quedó bandera de inválido |
| **`WHATSAPP_APP_SECRET`** | EB env | App Meta → configuración; si se exige firma webhook, actualizar y validar HMAC en entorno de ensayo antes de prod |

Nunca commitear valores. Tras cada rotación: anotar fecha, responsable (rol) y smoke webhook + un envío Meta autorizado.

## Referencias rápidas

- Deploy script: `scripts/eb_deploy_main.ps1`
- Precheck: `scripts/eb_precheck_main.ps1`
- Comandos: `meta_token_reset`, `campana_reanudar`, `campana_preflight` (si está desplegado)
- Panel infra: `/admin/infra/`
- Health profundo: `/health/deep/` (restringido)