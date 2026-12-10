# Política de conservación de datos eki (borrador)

**Versión:** borrador — bloque 7b estabilización (diciembre 2026).  
**Marco:** Ley 1581 de 2012 y normas complementarias (Colombia).  
**Alcance:** registros técnicos y operativos listados abajo. **No** sustituye la política de tratamiento ni el aviso al titular por cliente.

## Principios

1. **Finalidad y proporcionalidad:** solo se conserva lo necesario para prestar el servicio, soporte, seguridad, métricas y obligaciones aplicables.
2. **La Ley 1581 decide el plazo.** El costo de disco no decide el borrado. La retención se define por finalidad, base legal y plazo; la capacidad es decisión de Ops, no de cumplimiento.
3. **Distinto de «retención de estudiantes»:** la pantalla de esta política se llama **Conservación de datos**. `/admin/retencion/` y el Centro de Éxito miden **abandono y riesgo pedagógico**, no esta política ni plazos de borrado de logs.
4. **Este corte no purga.** `LOG_RETENCION_DIAS` sigue en `0`. El comando `anonimizar_logs_viejos` no está en el beat de Celery y este corte no lo agenda. No hay job nuevo de purga ni cambios de borrado sobre `WhatsappLog`, eventos de IA (`EventoIA`, `UsoLLM`), archivos (media), `AuditLog`, bandeja ni outbox.
5. **Finalidad y base legal antes de borrar.** En `WhatsappLog`, eventos de IA, archivos y auditoría, la finalidad y la base legal se escriben antes de borrar cualquier fila. El cuadro de abajo es borrador; mientras diga «revisar abogado», no se purga esa fila.
6. **Índice futuro, no ahora.** Si más adelante hace falta un índice para consultar por fecha u organización, va en una migración aparte con `AddIndexConcurrently` y `atomic = False`, con `EXPLAIN` antes y después. Este corte no agrega ese índice.

### Operación vigente (solo referencia)

La tarea `limpiar_logs_antiguos` (beat 02:00) ya purga tablas **técnicas** de idempotencia webhook (`WebhookEventoProcesado`, `WebhookFallido` > 10 días; `MetaWebhookEvento` > 30 días). Eso es operación de infraestructura, no esta política de datos personales; cualquier cambio de plazo allí es decisión aparte (Ops + Sec).

## Tabla por tipo de dato

| Tipo de dato | Contiene (resumen) | Finalidad del tratamiento | Base legal (borrador) | Plazo sugerido (borrador) | Responsable |
| --- | --- | --- | --- | --- | --- |
| **`WhatsappLog`** | Teléfono, texto de mensajes, IDs de canal, estado de entrega | Atender conversaciones, soporte, disputas de entrega, mejora del bot | Ejecución del contrato / relación con el titular; consentimiento (habeas) | **24 meses** tras la última interacción o baja del programa (**revisar abogado** si el cliente exige más en contrato B2B) | Ops + Legal |
| **`EventoIA`** | Eventos de aprendizaje e IA (módulo, intent, RAG, webhook…), enlace a estudiante/curso cuando aplica | Telemetría pedagógica, calidad de IA, auditoría interna de decisiones automáticas | Interés legítimo del responsable (**revisar abogado**) + contrato con la organización | **24 meses** desde el evento; eventos ligados a certificación: alinear con `AuditLog` | Ops + Legal |
| **`UsoLLM`** | Modelo, tokens, costo estimado, contexto de llamada (sin duplicar todo el prompt en logs públicos) | Control de costos, límites, facturación interna y abuso | Interés legítimo (**revisar abogado**) | **18 meses** | Ops |
| **Media en S3** (módulos, diplomas, adjuntos de campaña, RAG comercial) | Imagen, audio, video, PDF; a veces datos del titular en diplomas | Entrega de contenido, certificación, campañas autorizadas | Contrato; consentimiento para datos del titular en diploma | Contenido del curso: vida del convenio + **12 meses**; diplomas verificables: **mínimo plazo de prescripción** de reclamos sobre certificación (**revisar abogado**, orientación 5–10 años) | Ops + Legal |
| **`AuditLog` (certificados)** | Quién generó, envió, verificó o descargó; referencias a certificado y canal | Trazabilidad de emisión, fraude, reclamos de terceros | Obligación legal / interés legítimo reforzado (**revisar abogado**) | **5 años** mínimo sugerido; no borrar mientras exista certificado vigente verificable | Ops + Legal |
| **Bandeja (`EntradaBandeja`)** | Payload JSON entrante, teléfono, orden de procesamiento | Ordenar y reintentar webhooks sin perder mensajes | Contrato; seguridad del servicio | **90 días** tras procesado o descarte (**revisar abogado** si el payload conserva PII completa) | Ops |
| **Outbox (`OutboxEnvio`, `EventOutbox`)** | Correlación de envío, teléfono, estado, errores | Garantizar entrega única y recuperación ante fallos | Contrato; seguridad del servicio | **90 días** en estados terminales (`ENVIADO` / `ERROR` resuelto); registros `INCIERTO` hasta resolución + **30 días** | Ops |

## Minimización y PII

- No registrar cédula ni datos sensibles en `WhatsappLog.mensaje` si el flujo ya los persistió en `Estudiante`.
- Plantillas Meta/Twilio: PII en variables en runtime, no en cuerpo fijo de plantilla (ver skills Legal / Growth).
- Exportaciones y pantallas «Conservación de datos» deben respetar aislamiento por organización (portal y admin).

## Próximos pasos (fuera del 7b)

1. Revisión jurídica del cuadro de plazos y bases («revisar abogado»).
2. Incorporar plazos al aviso de tratamiento y anexos B2B.
3. Implementar jobs de purga/anonymización **solo** tras aprobación Legal y pruebas en Postgres (un tipo de dato por commit).
4. UI admin «Conservación de datos»: lectura de esta política + estado (conteos, última fecha); sin confundir con `/admin/retencion/`.
5. Índice de consulta, si hace falta: migración aparte, `AddIndexConcurrently`, `atomic = False`, `EXPLAIN` antes y después.

## Control de cambios

| Fecha | Cambio |
| --- | --- |
| 2026-12-01 | Borrador inicial bloque 7b; sin implementación de borrado |
| 2026-12-09 | Corte sin purga: Ley 1581 fija el plazo; `LOG_RETENCION_DIAS` sigue en 0; `anonimizar_logs_viejos` no entra al beat; índice futuro en migración aparte |