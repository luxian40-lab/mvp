# Guía de plataforma eki 1.0

Documento vivo del producto. Corte **29 de noviembre de 2026**. Meta (WhatsApp Cloud API) es el canal del estudiante. Twilio queda para *aula*, demos y restos HSM. Si un párrafo viejo de julio/octubre choca con este archivo, **manda este**.

**Producción:** Elastic Beanstalk `eki-prod-final` + `eki-ai-workers` (Python 3.11), RDS, S3 `eki-produccion`, Celery y Redis.  
**Deploy:** confirmar siempre con `eb status` (el tip de git puede ir adelante del label en EB). Rollback: anotado en cada deploy / en `docs/CONTINUAR_EKI.md`.  
**Repositorio:** monolito Django. Mapa largo histórico: `docs/GUIA_PLATAFORMA_EKI.md`. Deuda y ovillo: sección 11 de este archivo + `docs/PLAN_MODULARIDAD_EKI.md`.

---

## 1. Qué es eki

eki forma personas por WhatsApp y, cuando hace falta, en un aula web. El estudiante avanza con *listo* / *continuar*. La organización ve el programa en el portal. El equipo eki opera en el admin Unfold.

No es una app móvil nativa ni un LMS SCORM. El contenido se escribe una vez (curso, módulo, paso) y sale por WhatsApp y por el aula.

| Quién | Dónde |
|-------|--------|
| Estudiante | Líneas Meta (abajo), y aula `aprende.eki.technology` si pide *aula* |
| Coordinador de la organización | Portal `app.eki.technology` |
| Equipo eki | Admin `admin.eki.technology` |
| Quien compra en la vitrina | Studio `studio.eki.technology` (aparte del aula) |

---

## 2. Tres líneas Meta (y Twilio aparte)

Modelo de producto: **varias líneas, un motor de curso**. Cada línea tiene perfil (capacidades). Vendrán más; una línea nueva = perfil nuevo, no un webhook nuevo. Detalle: `docs/PLAN_MODULARIDAD_EKI.md` §1.

| Línea | Uso | Ejemplo que cuidamos |
|-------|-----|----------------------|
| **L1 principal** | Menú Formación / Asesoría, cursos, agentes, cupo | Lhaura vet y resto “completa” |
| **L2 solo cursos** | Curso lineal por campaña (sin menú de asesores) | Alitic · Crea y Vende |
| **L3 registro** | Registro (Flow) → cursos del enlace / organización | AgriCapital (+57 301 901 8929) |

La respuesta sale por el `phone_number_id` al que escribieron. Plantillas y WABA son por cuenta: **una plantilla no cruza de WABA**.

### Meta vs Twilio (hoy, en simple)

| | Realidad |
|--|----------|
| **Producto (alumnos)** | Entra y sale por **Meta** (L1/L2/L3). |
| **Código con nombre Twilio** | Sigue existiendo (`webhook_twilio`, `_procesar_twilio_webhook_cuerpo`). Meta **reusa esa cocina** por dentro. El nombre engaña. |
| **Número Twilio** | Puerta: *aula* (código Aprende) o aviso de que el curso está en Meta. No es el curso de producto. |
| **Regla del repo** | Meta = canal principal. Twilio = demo / histórico / aula. Sender intercambiable. |

Diploma y PQRS de producto salen por Graph (Meta). El aviso `HX…` de Twilio del diploma es resto hasta que la plantilla Meta esté aprobada y un envío real salga bien.

---

## 3. Planes de la línea principal (L1)

El plan vive en la organización (`Cliente.plan_linea_meta`) y se puede pisar por grupo. Override por persona en Sesiones menú sandbox.

| Plan | Qué abre | Cursos nuevos / mes | Preguntas asesor / mes |
|------|----------|---------------------|------------------------|
| **OP1** `curso_asesor` | Formación y Asesoría | 1 | 30 (u otro tope en settings) |
| **OP2** `cursos` | Solo Formación | 2 | 0 |
| **OP3** `asesor` | Solo Asesoría | 0 | 60 (u otro tope) |

L2 y L3 no usan este menú igual: L2 es curso directo; L3 es registro + oferta de la organización del enlace.

---

## 4. Asesoría (L1)

Lista de oficios (Agrónomo / Coach / Profesor IA / Ventas / Finanzas; nombres pueden variar en copy). Cupo por persona y mes. Trato de usted. Derivación por pregunta detrás de flags (`EKI_ASESORIA_PREGUNTA`, ficha de negocio, etc.). Nat de organización sigue por su número comercial aparte.

---

## 5. Portal, aula, Studio, admin

| Superficie | Host | Qué hay |
|------------|------|---------|
| Portal | `app.eki.technology` | Coordinación: cursos, analítica/NPS/retención, herramientas. |
| Aula | `aprende.eki.technology` | Estudio web; entra con *aula* por WhatsApp. |
| Studio | `studio.eki.technology` | Catálogo / checkout. |
| Certificados | `certificados.eki.technology` | Verificación pública. WhatsApp manda imagen/plantilla Meta. |
| Admin | `admin.eki.technology` | Unfold: operación, contenido, campañas, Builder, etc. |

Identidad: `#9A6CAC` / `#7A4E8E` / `#5F3A6E`.

**Pendiente de plan (29 nov):** revisión completa del admin pestaña a pestaña + analítica para crecer el equipo (corte paralelo en el plan de estabilización). No es el camino del webhook.

---

## 6. Plantillas y ventana Meta

- Alta en la WABA de esa línea; solo se envía si está **APPROVED**.
- HTTP 200 de Graph ≠ entregado. Fallos típicos por webhook de estados: `131026`, `131047` (ventana 24 h), `131048`, `131049` (ecosistema / engagement).
- Habeas / botones fuera de ~24 h: el producto ya evita mandar botones si no hay ventana (corte nov 2026).
- Umbrales (mps, tamaños, errores) salen de **settings**, no fijos en código.

---

## 7. Operar sin perderse

- Confirmar línea del cliente antes de enviar (L1 / L2 / L3): no mezclar WABA ni plantillas.
- Curso en carrusel L1: marcar **En el menú de Formación** (u oferta de la org en L3).
- Número interno de prueba: el de la guía larga / settings de prueba. No usar el de un cliente en sesión real.
- Correo semanal Andrés (cohorte sep Alitic / Lhaura / AgriCapital): `EKI_REPORTE_CLIENTES_EMAIL`; novedades fijas en `/admin/novedades-eki/`.
- Handoff corto de sesión: `docs/CONTINUAR_EKI.md` (bloque de arriba = “dónde vamos”).
- Admin sin iconos tras `setenv`: suele faltar `collectstatic` (gancho de plataforma).

---

## 8. Lecturas

| Documento | Para qué |
|-----------|----------|
| `docs/CONTINUAR_EKI.md` | Handoff vivo + historial de deploys |
| `docs/PLAN_MODULARIDAD_EKI.md` | Dos/tres líneas, motor, fases A–H4 |
| `docs/PLAN_MAESTRO_ESTABILIZACION_EKI.md` | Bloques 0–8, padrón 5.000 |
| `docs/PLAN_ESCALABILIDAD_EKI.md` / `PLAN_WORKERS_EKI.md` | Colas, Redis, dos cajas (sin autoescalado AWS en el plan) |
| `docs/PLAN_ADMIN_UNFOLD_CLARIDAD.md` | Nombres claros en el admin |
| `docs/GUIA_PLATAFORMA_EKI.md` | Mapa largo histórico |
| `docs/NAT_GUIA_COMPLETA.md` | Bot comercial de organización |
| `docs/EKI_UNFOLD_ADMIN.md` / `EKI_STUDIO.md` / `EKI_APRENDE_REFERENCES.md` | Superficies |

---

## 9. Nota histórica (octubre 2026)

El texto largo de Andreina / Igualluisa, el clon de línea 8063 y el deploy `linea2-clon-20261008-085700` quedan como **historia de diagnóstico** en git (commits previos de esta guía). Ya no describen la topología actual (L2/L3 y AgriCapital). No usar esos phone id como verdad operativa sin verificar el entorno.

---

## 10. Dónde va la espaguetización real (29 nov 2026)

Medición con `python scripts/ratchet_complejidad.py` sobre el tip de `origin/main` ese día.

### Dos números (no confundir)

| Cifra | Valor | Qué es |
|-------|------:|--------|
| **Ciclo en vivo** (`ciclo_mayor` medido) | **27** | Círculo real de imports hoy. Meta del plan: **&lt;30**. |
| **Baseline en JSON** (`scripts/complejidad_baseline.json`) | **208** | Tope viejo del freno; **aún no** se bajó con `--actualizar`. |
| Atajos sueltos en raíz (vivo) | **~11** | Antes el papel decía ~231. |
| Imports `core` → portal/Aprende/Studio | **0** | H3 cumplido; mantener. |

Si alguien dice “seguimos en 208”, está leyendo el **papel**. Si dice “vamos en 26/27”, está leyendo la **medición** (correcto para el ovillo).

### Qué ya se desenredó

- Fases A–D (contratos, canal, turno/perfil, motor partido a `estados/`).
- H1 modelos; H2 paquetes + reexports; H3 sin imports a apps de arriba.
- E4 / G4–G6 en main (flags de comportamiento apagados).
- Bloque 2: outbox, sleeps de conversación → Celery, workers mapeados.
- H4 en curso: retiro de atajos + `importlib` / lazy para bajar el SCC → **27 en vivo**.

### Qué sigue amarrado (los 27 del círculo)

Campañas ↔ canal ↔ curso ↔ líneas ↔ `tasks` ↔ unos agentes / certificados / `response_templates` / `twilio_transporte`. Es el **puente residual** del envío y del curso, no “todo `core`”.

### Qué aún duele (pero no es el ciclo)

- Funciones &gt;150 líneas (admin, analítica, selector, cuerpo ~400, etc.): el freno las marca; partir = otro corte.
- Admin `cursos` / `estudiantes` enormes: duelen al **equipo**, no al webhook; van en el frente admin+analítica del plan de estabilización.
- Twilio en el nombre del motor: legado; producto ya es Meta.

### Padrón y escala (honesto)

- Plan escrito: **~5.000** estudiantes con goteo, sin autoescalado AWS.
- **200k** no está prometido en este documento: pediría más capas (colas, Meta, admin, datos).
- Orden sano: no mezclar H4 a media fusión con ops de cohortes ni con rediseño de admin en el mismo commit.

### Cómo volver a medir

```text
python scripts/ratchet_complejidad.py
```

Mirar la columna **actual** de `ciclo_mayor` y `archivos_sueltos_core`. Bajar el JSON solo con `--actualizar` cuando el equipo acepte el nuevo piso a propósito.

### Cómo arreglarlo de verdad (H5)

No es “bajar el ciclo otra vez”. Orden en `docs/PLAN_MODULARIDAD_EKI.md` §4c y en el plan de estabilización:

**R0** baseline verdad → **R1** puente SCC (opcional bajo 27) → **R2** partir motor conversación → **R3** bot comercial → **R4** tasks/certificados → **R5** nombres Meta/`core.canal` → **R6** admin+portal (equipo) → **R7** excepts por oleadas.

Si hay poco tiempo: **R0 + R2 + R6**.
