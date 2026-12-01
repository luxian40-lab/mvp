# Informe T2 — Safety net y repair path (solo lectura / ops)

Fecha: 1 de diciembre de 2026. Complementa Corte T (plan estabilización) y
`docs/REGLAS_ESTABILIDAD_EKI.md` (S1/S2/S3) cuando ese doc esté en main.

## Qué cambió en código (T6, mismo frente)

- Helper `core/canal/safety_net_wa.py`.
- El `except` de `_procesar_twilio_webhook_cuerpo` llama `enviar_safety_net`.
- Turno **Meta**: sale por `sender_de_linea(phone_id)` (Graph). No instancia
  `twilio.rest.Client`.
- Turno **Twilio** (demo/aula): sigue por Client.
- Log estructurado: `safety_net_wa canal=… phone_id=… sid=… causa=…`.
- Suelta `_leccion_enviando` aunque Graph falle.

## Post-deploy (gate T2, 15 min)

Solo lectura. Sin contactar alumnos (R6).

```text
python manage.py radar_lineas
python manage.py inventario_trabados
```

Buscar en logs de la caja:

```text
safety_net_wa canal=
```

Señales:

| Señal | Acción |
|---|---|
| Ráfaga de `safety_net_wa` al minuto del deploy | Deploy drain: esperar cola quieta; no redeploy encima |
| `problema_tecnico` en inventario > 0 | Revisar logs por `phone_id`; no contactar desde ingeniería |
| `error_meta_p0` en inventario | Ver `META_ERROR_ACCIONES` (M1) y Corte M |
| `lock_leccion` > 0 | T1: soltar locks viejos (hoy en prod estaba en 0) |

## Repair path (orden fijo)

1. Contener: `/health/` 200, `eb status` Ready/Green.
2. Clasificar: ¿A (WA) o B (portal)? No parchear la otra.
3. Evidencia: `radar_lineas` + `inventario_trabados` + líneas `safety_net_wa`.
4. Arreglo mínimo + test; un comportamiento por commit.
5. Deploy solo de ese arreglo (pedido explícito) o rollback del label.
6. Anotar label + rollback en `docs/CONTINUAR_EKI.md`.

## Fuera de este informe

- M2 (pausa campaña ante 131042/190).
- T4 retorno de asesoría.
- Contactar alumnos / reenganche → Ops con pedido explícito.
