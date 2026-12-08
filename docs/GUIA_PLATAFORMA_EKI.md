# Guía completa de la plataforma eki

Documento de referencia para el equipo de producto, operaciones, contenido y desarrollo. Explica **qué hace eki**, **cómo se conectan las piezas**, **cómo operar cada superficie** y **cómo configurar cursos** para WhatsApp y aula virtual.

**Producto vigente (6 octubre 2026):** [`docs/GUIA_PLATAFORMA_1.md`](GUIA_PLATAFORMA_1.md). Ese archivo es la guía 1.0 de lo que está en producción: línea Meta, cinco agentes por oficio, portal sin el pulso del inicio, y el hueco de la cuenta WABA. Lo de abajo sigue como mapa largo.

**Última actualización del mapa largo:** 6 octubre 2026 (cabecera y sección 26). El cuerpo de julio no se reescribió.  
**Entorno producción:** AWS Elastic Beanstalk `eki-prod-final`  
**Repositorio:** monolito Django (`mvp_project/`)  
**Deploy vigente:** `main-20261005-183847`. Rollback inmediato: `main-20261005-182543`.  
**Lectura CTO:** el producto en prod es un monolito operativo: WhatsApp pedagógico + portal B2B (**Centro de Éxito** con reenganche WA automático), certificados funder-grade (PNG+PDF+hash), media con reintento/recuperación, aula/Studio, gamificación, GEI y Nat comercial. El **admin Unfold** es la consola del equipo eki (Inicio ejecutivo, analítica por tabs, Copiloto ops, Module Builder, Course Engine, Knowledge Studio). La sección **25** cubre seguridad; el documento hermano `docs/EKI_PRODUCTO_PROFUNDO.md` explica cada módulo en profundidad (por qué existe, fallos, pruebas, refactor, pitch).

**Documentos relacionados:**

| Documento | Para qué sirve |
|-----------|----------------|
| `docs/GUIA_PLATAFORMA_1.md` | Producto vigente al 6 de octubre 2026 (línea Meta, agentes, portal) |
| `docs/EKI_PRODUCTO_PROFUNDO.md` | Entender eki a detalle: por qué / si falla / cómo probar / refactor / pitch por módulo |
| `docs/AUDITORIA_ARQUITECTURA_EKI.md` | Deuda técnica, archivos críticos, seguridad P0–P3 |
| `docs/REFACTOR_VIEWS.md` | Cómo se partió `core/views.py` en el paquete `core/views/` (movimiento, sin reescribir) |
| `docs/CHECKLIST_PRE_DEPLOY.md` | Comandos y smoke tests antes de cada deploy |
| `docs/EKI_STUDIO.md` | Catálogo, inscripción y DNS de eki Studio |
| `docs/EKI_APRENDE_REFERENCES.md` | Aprende como producto LMS: Moodle/Canvas + diseño M3/Carbon/Primer/Mobbin/Tabler |
| `docs/EKI_UNFOLD_ADMIN.md` | Admin Unfold: docs oficiales y guía de cambios solo admin |
| `docs/INSTRUCTIVO_EKI_RECOLECCION_GEI.md` | Recolección de datos GEI por WhatsApp, fichas y export |
| `docs/INFRAESTRUCTURA_EKI_PARA_CLOUDFLARE.md` | DNS, EB, variables `EKI_ALLOWED_HOSTS` |
| `docs/NAT_GUIA_COMPLETA.md` | Nat comercial en profundidad |

---

## Tabla de contenidos

1. [Visión y propuesta de valor](#1-visión-y-propuesta-de-valor)
2. [Arquitectura general](#2-arquitectura-general)
3. [Superficies del producto](#3-superficies-del-producto)
4. [Modelo de datos del negocio](#4-modelo-de-datos-del-negocio)
5. [Contenido didáctico: curso, módulo, sección, paso](#5-contenido-didáctico-curso-módulo-sección-paso)
6. [Flujo WhatsApp del estudiante](#6-flujo-whatsapp-del-estudiante)
7. [Drip: liberación temporal de contenido](#7-drip-liberación-temporal-de-contenido)
8. [Campañas y comunicación masiva](#8-campañas-y-comunicación-masiva)
9. [Aula virtual (aprende)](#9-aula-virtual-aprende)
10. [Portal B2B (app)](#10-portal-b2b-app)
    - [10.5 ¿Qué es GEI? ¿Qué es Nat?](#105-qué-es-gei-qué-es-nat)
11. [Admin operaciones](#11-admin-operaciones)
    - [11.5 Inicio ejecutivo](#115-inicio-ejecutivo-admin)
    - [11.6 Tonos Cielo / Marca / Oscuro](#116-tonos-cielo--marca--oscuro)
    - [11.7 Copiloto ops](#117-copiloto-ops)
    - [11.8 Module Builder y Course Engine](#118-module-builder-y-course-engine)
    - [11.9 Analítica y métricas honestas](#119-analítica-y-métricas-honestas)
    - [11.10 Knowledge Studio, AI Ops y territorio](#1110-knowledge-studio-ai-ops-y-territorio)
12. [Gamificación](#12-gamificación)
13. [Certificados y verificación](#13-certificados-y-verificación)
14. [Empleabilidad y formularios externos](#14-empleabilidad-y-formularios-externos)
15. [Retención y Centro de Éxito del Programa](#15-retención-y-centro-de-éxito-del-programa)
16. [Integraciones (Twilio, S3, IA)](#16-integraciones-twilio-s3-ia)
17. [Tareas en segundo plano (Celery)](#17-tareas-en-segundo-plano-celery)
18. [Infraestructura y despliegue](#18-infraestructura-y-despliegue)
19. [Guía operativa: publicar un curso de punta a punta](#19-guía-operativa-publicar-un-curso-de-punta-a-punta)
20. [Guía operativa: probar antes de producción](#20-guía-operativa-probar-antes-de-producción)
21. [Resolución de problemas frecuentes](#21-resolución-de-problemas-frecuentes)
22. [Glosario](#22-glosario)
23. [Historial de capacidades (julio 2026)](#23-historial-de-capacidades-julio-2026)
24. [CTO — Clima Open-Meteo para Nat](#24-cto--clima-open-meteo-para-nat)
25. [CTO — Seguridad frente a inyección de datos](#25-cto--seguridad-frente-a-inyección-de-datos)
26. [Línea Meta, planes y agentes (1 octubre 2026)](#26-línea-meta-planes-y-agentes-1-octubre-2026)

> **Entender el producto a fondo** (por qué / fallos / pruebas / refactor / pitch): [`docs/EKI_PRODUCTO_PROFUNDO.md`](EKI_PRODUCTO_PROFUNDO.md).

---

## Estado del producto al 1 octubre 2026 (resumen ejecutivo)

Lo que un coordinador o un inversor debe entender **hoy**, sin leer todo el documento:

| Superficie | Qué está vivo |
|------------|----------------|
| **WhatsApp Meta** | Línea principal de producto. Menú Formación / Asesoría según plan (OP1, OP2, OP3). *listo* entrega el módulo completo de una vez. Reacción ⏳ en el mensaje del usuario y ✅ cuando llega la respuesta. Rachas dentro del primer mensaje del día. Twilio queda como **canal demo**. |
| **Portal** (`app.eki.technology`) | Coordinación B2B. El inicio ya no muestra «¿Cómo va mi programa?» ni la tarjeta de Métricas. Siguen cursos, herramientas y el mapa. Centro de Éxito, suscripción, certificados y productos opcionales siguen en sus pantallas. |
| **Aula** (`aprende.eki.technology`) | Estudio, tareas, biblioteca, perfil, ranking. Login: escribir ***aula*** por WhatsApp → enlace/código (no OTP saliente en frío). |
| **Studio** (`studio.eki.technology`) | Catálogo, inscripción, checkout **Wompi** → handoff firmado a Aprende. Producto **aparte** de Aprende (sin cable en el mapa del admin). |
| **Certificados públicos** | `certificados.eki.technology/verificar-certificado/<codigo>/` — org, documento enmascarado, horas, SHA-256, **Descargar PDF**. WhatsApp sigue enviando PNG. |
| **Admin** (`admin.eki.technology`) | Consola maestra Unfold: **Inicio** (KPIs, mapa Colombia, ecosistema, alertas), **Analítica** por tabs, **Copiloto ops**, campañas HSM, Module Builder, Course Engine, Knowledge Studio, AI Ops, cobertura, infra. Tonos **Cielo / Marca / Oscuro**. |
| **Agentes de la línea Meta** | Cinco oficios, sin nombre propio: Agrónomo eki, Coach eki, Profesor IA, Ventas eki, Experto en finanzas. Chat en **gpt-5-mini**; la pregunta técnica del agrónomo sube a **gpt-5**. Si el modelo falla, hay un segundo intento y luego una respuesta del mismo oficio. |
| **Infra** | EB `eki-prod-final` (Python 3.11), RDS, S3 `eki-produccion`, Celery+Redis. El beat vivo es el de `mvp_project/celery.py`: reenganche drip a las **08:00** (`America/Bogota`). Cloudflare. Deploy `main-20261005-183847`. |

**Identidad visual vigente:** portal/Studio/Aprende = morado eki `#9A6CAC` / `#7A4E8E` / profundo `#5F3A6E`. Admin Unfold + skins Cielo (azul ops) / Marca (lavanda) / Oscuro (carbón). Favicons distintos por producto.

**Qué no es eki todavía:** app móvil nativa, LMS SCORM completo, drip/whitelist self-serve completo en portal (sigue admin eki), emitir/anular masivo de certificados desde portal, predicción ML de retención. El Centro de Éxito **sí** muestra riesgo. El reenganche de drip sigue a las 08:00. A las 09:00 el beat llama `reenganche_inactivos_diario`, que no envía nada mientras `REENGANCHE_INACTIVOS_ENABLED` esté en false.

---

## 26. Línea Meta, planes y agentes (1 octubre 2026)

Esta sección es la que manda si choca con un párrafo de julio o septiembre. El producto que el estudiante usa hoy es la **línea Meta** (Cloud API). Twilio sigue para campañas HSM históricas y como línea demo.

### 26.1 Dos canales

| Canal | Rol | Plan si la persona no tiene uno asignado |
|-------|-----|-------------------------------------------|
| **Meta** | Producto. Menú, cursos, asesoría, fichas GEI. | `LINEA_META_PLAN_DEFAULT=curso_asesor` (OP1 temporal, para no dejar a nadie en blanco hasta asignar planes). |
| **Twilio** | Demo y campañas. No acumula rachas de la línea Meta. | `LINEA_DEMO_TWILIO_PLAN`, por defecto también OP1. |

Código: `core/planes_linea.py`, `core/sandbox_canal.py`, `core/sandbox_menu.py`.

### 26.2 Planes OP1, OP2 y OP3

El plan vive en la **organización** (`Cliente.plan_linea_meta`) y se puede **pisar por grupo** (`GrupoEstudiantes.plan_linea_meta`). Una misma empresa puede tener un grupo en OP1 y otro en OP2. Si la persona está en dos grupos con plan, gana el grupo más nuevo. Un grupo inactivo no cambia el plan del cliente. La suscripción vencida del cliente apaga también el plan del grupo.

Hay un override por persona en Admin → Sesiones menú sandbox (`SandboxCanalSesion.plan`). Ese gana sobre el grupo.

| Plan (valor en admin) | Qué ve | Cursos nuevos en el mes | Preguntas al asesor en el mes |
|------------------------|--------|-------------------------|-------------------------------|
| **OP1** `curso_asesor` | Formación y Asesoría | 1 | 30 |
| **OP2** `cursos` | Solo Formación | 2 | 0 |
| **OP3** `asesor` | Solo Asesoría | 0 | 60 |
| Vacío y sin default | Nada de la línea | 0 | 0 |

El cupo de cursos cuenta `ProgresoEstudiante.fecha_inicio` desde el día 1 del mes en Bogotá. El cupo de preguntas cuenta las que ya se registraron este mes.

**Menú y Formación cuando ya hay curso abierto este mes**

- Un curso abierto → entra a ese curso («Seguimos *nombre*», *listo* para seguir). No muestra el carrusel de cero.
- Dos o más → pregunta cuál (lista de WhatsApp).
- Cero → menú del plan y carrusel de Formación.

OP2 con un solo curso abierto entra a ese curso. El segundo cupo se usa cuando no hay ninguno abierto, o desde la ficha *ver curso*. *hola* y *menu* con un curso abierto entran al curso (o preguntan cuál). Asesoría se alcanza escribiendo *asesoria*. Si el plan incluye asesor, el mensaje del curso único lo recuerda.

### 26.3 Carrusel de Formación

No está fijo a tres cursos. Sale de `Curso` con `catalogo_menu=True`, `activo=True` y `cliente` vacío, ordenado por `orden`, nombre e id. Un curso general nuevo queda en el menú solo al crearlo. Para esconderlo, se desmarca **En el menú de Formación**. Los cursos de un cliente no salen para todo el mundo.

WhatsApp acepta de 2 a 10 tarjetas por carrusel. Si hay más de 10, sale un segundo carrusel (11 se parte en 9+2, porque una sola tarjeta no es válida). La imagen es la portada https del primer módulo, o una imagen conocida por nombre, o `carrusel_tiempo.jpg`. Los botones son *Ver curso* / *Más información*. Tarjetas viejas (`ver_riendas`, `ver_tiempo`, `ver_innovacion`) siguen inscribiendo.

### 26.4 *listo*, reacciones y rachas

- Un solo *listo* entrega el módulo. Un segundo *listo* mientras el primero va en camino no dispara otra copia. El candado dura mientras se envía y se suelta al terminar; si queda colgado más de 90 segundos, el siguiente *listo* lo toma.
- Los módulos de varias partes se envían **todas** en ese turno (texto, video, imagen, audio), no solo la primera.
- La espera no es un mensaje. Al mensaje del usuario se le pone ⏳ y, cuando la respuesta sale, cambia a ✅. No se guarda en el log de WhatsApp y no gasta cupo.
- La racha va **dentro** del primer mensaje del día, anclada a las insignias activas de tipo **RACHA** (3, 7, 14, 21 y 30 días: Constancia, Semana firme, Dos semanas, Hábito, Mes completo). El 🔥 va solo en la línea de la racha. El texto de la insignia no lleva emoji. Twilio no acumula esos avisos.

### 26.5 Asesoría: cinco oficios

Asesoría abre la lista de agentes. Cada uno recuerda su propia conversación. *reiniciar* corta esa memoria. *menu* vuelve al menú. No se presentan con nombre propio.

| Agente | Oficio | Para qué |
|--------|--------|----------|
| **Agrónomo eki** | Cultivo, plagas y suelo | El lote. No precios ni hábitos. En la línea comercial de una org el bot sigue entrando por `numero_whatsapp_nat`. |
| **Coach eki** | Hábitos y constancia | El primer paso. No cultivo ni precios. |
| **Profesor IA** | IA en el celular | Un ejemplo con el teléfono. No plagas ni ventas. |
| **Ventas eki** | Clientes, precio y cierre | A quién le vende. No plagas ni hábitos. |
| **Experto en finanzas** | Gastos, deudas y cuentas | El gasto o la deuda. No plagas ni cómo conseguir clientes. |

**Modelos (octubre 2026)**

| Uso | Variable | Default |
|-----|----------|---------|
| Chat normal (los cinco oficios, y el agrónomo en conversación) | `BOT_COMERCIAL_OPENAI_MODEL` | `gpt-5-mini` |
| Pregunta técnica del agrónomo (dosis, plaga, suelo, ficha) | `BOT_COMERCIAL_MODEL_TECNICO` | `gpt-5` |
| Clasificador corto de Nat | `BOT_COMERCIAL_MODEL_ROUTER` | `gpt-5-nano` |
| Foto | `BOT_COMERCIAL_VISION_MODEL` | `gpt-5-mini` |

No están en GPT-4.1. Mini alcanza para el chat corto. El modelo grande se paga solo en la pregunta técnica de Nat. Precios de referencia por millón de tokens: mini $0,25 entrada / $2 salida; gpt-5 $1,25 / $10; gpt-4.1 $2 / $8. Con 30 preguntas al mes, mini queda en centavos por persona.

**Si el modelo falla, igual se contesta**

1. Primer intento, con cupo de tokens suficiente para que el razonamiento no se coma la respuesta.
2. Si viene vacío o el intento falla (red, timeout), segundo intento con menos razonamiento.
3. Si tampoco hay texto, una respuesta del **mismo tema**: miedo a fallar, estancamiento, precio, duda de IA o, en Nat, la ficha que ya había o la pregunta de cultivo. No se manda una frase genérica de «20 minutos» ni «no pude construir una respuesta».

Entrenar sin deploy: Admin → conocimiento de agentes. Lo aprobado entra al prompt. Lo que sale de una conversación queda sugerido hasta que alguien lo aprueba.

### 26.6 Ficha Preserva / GEI

Sigue siendo el formulario de la finca (contexto y balance). En la línea Meta el código puede abrir un **formulario nativo de WhatsApp** (botón *Llenar ficha*). Las respuestas caen en la misma ficha que el chat. Si el formulario no abre, se responde pregunta por pregunta; ese camino no se apagó.

Para que el botón salga hace falta `WHATSAPP_BUSINESS_ACCOUNT_ID` en el servidor. **Hoy esa variable está vacía**, así que en producción la ficha llega como preguntas en el chat. Publicar el Flow no lista la cuenta sola: el token manda mensajes, pero no está ligado a un negocio de Meta. Cuando se cargue el id, el tipo de formulario guarda `meta_flow_id`. Para volver a publicar después de editar preguntas, se borra ese id en Admin → Formularios → tipo.

### 26.7 Aula, portal y Studio siguen separados

| Producto | Host | Qué no mezclar |
|----------|------|----------------|
| **Aprende** | `aprende.eki.technology` | Aula del estudiante. Entra con *aula* en WhatsApp. No es el portal ni Studio. |
| **Portal** | `app.eki.technology` | Coordinación de la organización. |
| **Studio** | `studio.eki.technology` | Vitrina y compra. El handoff al aula es un puente firmado, no la misma interfaz. |
| **Admin** | `admin.eki.technology` | Operación eki. El Inicio dice **Ecosistema eki**. |

### 26.8 Dónde se opera en el admin

Detalle de pantallas: `docs/EKI_UNFOLD_ADMIN.md`.

- Cliente → **Datos y logo** → Plan línea Meta. También es columna del listado.
- Grupos de estudiantes → plan del grupo (vacío = el del cliente).
- Curso → **En el menú de Formación** (`catalogo_menu`).
- Insignias tipo RACHA, sin emoji en el texto.
- Formularios → `meta_flow_id`.

### 26.9 Probar

Teléfono interno autorizado: `573026480629` (celular `3026480629`). No usar el número de un cliente que esté en una sesión real.

---

## 1. Visión y propuesta de valor

### 1.1 Qué es eki

eki es una **plataforma de formación profesional** diseñada para programas B2B en Colombia y Latinoamérica: cooperativas, cámaras de comercio, fondos de empleo, ONG y empresas que capacitan a poblaciones en territorio rural o urbano con **bajo ancho de banda** y **alto uso de WhatsApp**.

El diferenciador no es “otro LMS web”, sino un **motor conversacional** que:

- Entrega microlecciones por WhatsApp con multimedia optimizada.
- Controla el avance con la palabra **listo** (sin depender de apps móviles).
- Aplica **drip** (liberación programada) para cohortes y calendarios académicos.
- Ofrece **portal** a coordinadores (métricas + **Centro de Éxito**: quién abandona, por qué, qué hacer hoy), **aula virtual** para estudio y **eki Studio** para catálogo e inscripción.
- Emite **certificados** verificables y conecta con **empleabilidad** cuando el cliente lo contrata.
- Recolecta **datos de finca (GEI)** y asiste **ventas agrícolas (Nat)** cuando el cliente contrata esos módulos en el portal.

### 1.2 Usuarios del sistema

| Actor | Rol | Canal principal |
|-------|-----|-----------------|
| **Estudiante** | Persona en formación | WhatsApp + aula + Studio |
| **Coordinador B2B** | Responsable del programa en la organización | Portal `app.eki.technology` |
| **Docente / facilitador** | Crea o revisa contenido | Admin eki + aula profesor |
| **Operaciones eki** | Staff interno | Admin `admin.eki.technology` |
| **Sistema** | Campañas, certificados, drip | Celery + webhooks |

### 1.3 Principio de diseño: un solo contenido, varios canales

Todo el material didáctico vive en **PostgreSQL** y **S3**. WhatsApp, el aula y las métricas del portal leen **los mismos modelos** (`Curso`, `Modulo`, `PasoModulo`, `ArchivoModulo`). No hay “copia paralela” del curso para web: si subes un video en admin, ese video puede llegar por WhatsApp y verse en el aula (si el módulo está liberado para ese estudiante).

```
Admin configura
    Curso
      └── Módulo
            ├── Sección (bloque por cada "listo" en WA)
            │     └── Paso / microcontenido (texto + media)
            ├── ArchivoModulo (PDF, video, imagen, audio)
            └── Campos legacy: contenido, video_url, archivo_pdf

                    ↓ misma fuente de verdad ↓

    WhatsApp          Aula virtual        eki Studio         Portal
 (entrega activa)   (consulta pasiva)  (catálogo/inscrip.) (métricas + Centro de Éxito)
```

---

## 2. Arquitectura general

### 2.1 Stack tecnológico

| Capa | Tecnología |
|------|------------|
| Backend | Python 3.11, Django 5.2 |
| Base de datos | PostgreSQL (RDS en prod; SQLite en local sin VPN) |
| Archivos | AWS S3 bucket `eki-produccion` |
| Cola async | Celery + Redis (en la misma instancia EB) |
| Hosting | AWS Elastic Beanstalk |
| CDN / TLS | Cloudflare |
| Mensajería | **Meta WhatsApp Cloud API** (línea principal); Twilio demo y campañas HSM históricas |
| IA | OpenAI / Google Gemini (tutor educativo, PQRS, Nat comercial, formulario GEI) |
| Admin UI | Django Admin + **Unfold** (tema eki) — ver `docs/EKI_UNFOLD_ADMIN.md` |

### 2.2 Aplicaciones Django

| App | Responsabilidad |
|-----|-----------------|
| **core** | Modelos centrales, webhooks WhatsApp, drip, campañas, certificados, RAG |
| **portal** | Portal B2B para clientes |
| **aprende** | Aula virtual: estudio, tareas, ranking, biblioteca |
| **studio** | Catálogo e inscripción (eki Studio); creadores (roadmap) |
| **formulario** | GEI: inventario de gases de efecto invernadero (fichas y formularios WhatsApp) |
| **integrations** | Fachada URL `/api/` hacia LXP |
| **learning** | Scaffold de migración futura (proxies) |
| **agents_edu / agents_commercial** | Agrupación admin de bots IA |

**Regla de dependencia:** `aprende` y `portal` importan de `core`, no al revés.

### 2.3 Diagrama de arquitectura

```mermaid
flowchart TB
    subgraph usuarios [Usuarios]
        EST[Estudiante WhatsApp]
        COORD[Coordinador B2B]
        STAFF[Staff eki]
    end

    subgraph dominios [Dominios producción]
        ADM[admin.eki.technology]
        APP[app.eki.technology]
        APR[aprende.eki.technology]
        STU[studio.eki.technology]
    end

    subgraph aws [AWS]
        EB[Elastic Beanstalk]
        RDS[(PostgreSQL RDS)]
        S3[(S3 media)]
        REDIS[(Redis)]
    end

    subgraph externos [Externos]
        TW[Twilio WhatsApp]
        CF[Cloudflare]
    end

    EST --> TW --> CF --> EB
    COORD --> CF --> APP
    STAFF --> CF --> ADM
    EST --> CF --> APR
    EB --> RDS
    EB --> S3
    EB --> REDIS
    EST --> CF --> STU
    EB --> TW
```

### 2.4 Enrutamiento HTTP principal

Archivo: `mvp_project/urls.py`

| Ruta | Destino |
|------|---------|
| `/health/` | Health check para EB |
| `/admin/` | Django Admin (Unfold) |
| `/portal/` | App portal B2B |
| `/aprende/` | Aula virtual (estudio) |
| `/studio/` | eki Studio (catálogo e inscripción) |
| `/webhook/whatsapp/` | Webhook Twilio educativo |
| `/webhook/ia-bot-comercial/` | Bot comercial Nat (encola Celery) |
| `/admin/copiloto/ask/` | JSON del Copiloto ops (staff) |
| `/admin/module-builder/<id>/` | Module Builder WA |
| `/admin/curso/<id>/course-engine/` | Course Engine (media IA) |
| `/admin/knowledge-studio/` | HITL RAG Nat |
| `/admin/ai-ops/eventos/` | Eventos IA / replay |
| `/api/` | API LXP (integrations)
| `/verificar-certificado/<codigo>/` | Verificación pública (HTML) |
| `/verificar/?code=` | Compat. formato antiguo → redirect |
| `certificados.eki.technology` | Host público de QR (CNAME → EB) |

**Redirección por subdominio** (`root_redirect`):

| Host | Redirige a |
|------|------------|
| `app.eki.technology` | `/portal/login/` |
| `admin.eki.technology` | `/admin/` |
| `aprende.eki.technology` o `aula.eki.technology` | `/aprende/` |
| `studio.eki.technology` | `/studio/` |

---

## 3. Superficies del producto

### 3.1 Admin operaciones (`admin.eki.technology`)

**Quién:** equipo eki con usuario Django `is_staff=True`. Los clientes **no** entran aquí.

**Para qué:**

- **Inicio** (`/admin/`): pulso del día — KPIs, mapa de cobertura, ecosistema, alertas WA/media/infra, Copiloto.
- **Analítica** (`/admin/dashboard/`): Cursos y avance, Centro de Éxito, Nat, IA/Twilio, Pulso con filtros/Excel.
- Crear organizaciones (`Cliente`) y sus cursos; módulos, microcontenidos, multimedia, drip.
- **Module Builder** y **Course Engine** para armar y generar contenido WA.
- Gestionar estudiantes, grupos, campañas HSM (Twilio Content SID).
- Enviar certificados, auditar conversaciones, ajustar gamificación.
- Knowledge Studio (HITL Nat), AI Ops, territorio, cobertura, infra.
- Hub del aula: `/admin/aula-web/`. Manual interno: `/admin/instrucciones/`.

Es la **consola maestra**. Casi todo lo que el estudiante experimenta se configura aquí. Detalle en [§11](#11-admin-operaciones).

### 3.2 Portal B2B (`app.eki.technology`)

**Quién:** usuarios con `PortalUsuario` vinculado a un `Cliente` (no son staff Django).

**Roles típicos:** `admin`, `profesor`, `viewer`.

**Para qué:**

- Ver el estado del programa en **Inicio** (`/portal/dashboard/`): narrativa de coordinador, tarjetas de atención (sin avance, inactivos, PQRS, certificados), comparativa mes vs mes anterior, actividad reciente.
- Analítica: métricas detalladas, reportes Excel, gamificación.
- **Centro de Éxito** (`/portal/retencion/`): riesgo, predicción, mapa de abandono, embudo, curva, cohortes, WhatsApp Health y consultor de retención — ver [§15](#15-retención-y-centro-de-éxito-del-programa).
- Exportar datos, revisar campañas, empleabilidad.
- Configurar branding (logo, subtítulo del programa).
- Guía EKI: ayuda contextual por pantalla (no chatbot).
- Algunos clientes gestionan PQRS, GEI o Nat según `portal_productos`.

El portal **no reemplaza** al admin eki: es la cara visible del cliente sobre sus propios datos.

### 3.3 Aula virtual (`aprende.eki.technology`)

**Quién:**

- **Estudiante:** escribe *aula* en WhatsApp → enlace/código; o correo vía Studio.
- **Docente:** usuario del portal con rol profesor o admin de la organización.

**Para qué (solo estudio):**

- Consultar material ya liberado por drip/avance.
- Entregar y revisar **tareas** del curso.
- Ver **ranking** competitivo del grupo en cada curso.
- Biblioteca multimedia agrupada por curso y módulo.
- Perfil: datos, foto, puntos o promedio según gamificación.

**Qué no hace el aula:**

- No muestra catálogo ni inscripción pública → eso es **eki Studio** (`studio.eki.technology`).
- No sustituye el flujo *listo* de WhatsApp; es repaso y entrega formal.

**Navegación estudiante:** Mis cursos | Tareas | Biblioteca | Mi perfil. Enlace discreto a Studio para descubrir cursos nuevos.

La sesión de estudiante en Aprende (`aprende_estudiante_id`) es **propia del host** `aprende.*`. Studio no la comparte: el paso al aula usa handoff firmado (`/studio/ir-a-aprende/` → `/aprende/handoff/`).

### 3.4 eki Studio (`studio.eki.technology`)

**Quién:**

- **Estudiante:** cuenta correo (`CuentaAula`) o login cédula + WhatsApp B2B en Studio.
- **Creador / instructor:** panel creador + publicación de cursos.

**Para qué:**

- Vitrina de cursos con `visible_en_studio=True`.
- Inscripción self-service → crea `ProgresoEstudiante`.
- Tras inscribirse, **Ir al aula** abre Aprende vía handoff (sesiones separadas por subdominio).

**Diseño:** identidad propia de marketplace. Producto separado del aula (cookies y hosts aislados).

**Pagos (julio 2026):** cursos con precio pueden pagarse con **Wompi** (widget + webhook). Pago aprobado → inscripción / `ProgresoEstudiante` en Aprende. Variables EB: `WOMPI_PUBLIC_KEY`, `WOMPI_PRIVATE_KEY`, `WOMPI_INTEGRITY_SECRET`.

**Aislamiento (julio 2026):** `/admin/` solo en `admin.*`; `/portal/` en `app.*`; `/studio/` en `studio.*`; `/aprende/` en `aprende.*`/`aula.*`. Cookie de sesión **por host** (no `.eki.technology`).

**Operación:** en Admin → Cursos → marcar **Publicado en eki Studio** (`visible_en_studio`). Ver `docs/EKI_STUDIO.md` para DNS y variables EB.

**Rutas (`studio/urls.py`):**

| Ruta | Descripción |
|------|-------------|
| `/studio/` | Landing Studio |
| `/studio/cursos/` | Catálogo de cursos publicados |
| `/studio/cuenta/login/` | Login correo |
| `/studio/ir-a-aprende/` | Handoff firmado hacia Aprende |
| `/studio/inscribir/<id>/` | POST inscripción → `ProgresoEstudiante` |
| `/studio/creador/` | Página creadores (roadmap onboarding) |

Servicio catálogo: `studio/catalogo_service.py` (filtra `visible_en_studio=True`, mismo cliente o cursos generales).

### 3.5 WhatsApp (canal principal)

**Quién:** cualquier estudiante registrado con teléfono válido.

**Canal vigente:** línea **Meta**. Twilio queda como demo y para campañas HSM. El detalle de planes, menú, carrusel, *listo*, reacciones, rachas y agentes está en [§26](#26-línea-meta-planes-y-agentes-1-octubre-2026).

**Para qué:**

- Onboarding, lecciones, evaluaciones, certificados, PQRS, campañas.
- Formación y asesoría según el plan de la organización o del grupo.

**Número de prueba interno:** `573026480629` (celular `3026480629`).

---

## 4. Modelo de datos del negocio

### 4.1 Cliente (organización B2B)

Modelo: `core.Cliente`

Representa la empresa u organización contratante. Campos relevantes:

- `nombre`, contacto, email, teléfono.
- `activo`, fechas de suscripción.
- `modo_gamificacion`: puntos, calificación 1–5 o desactivada.
- `drip_modulos_solo_estudiantes_listados`: si True, solo estudiantes en lista blanca ven módulos fuera de calendario general.
- `portal_productos`: qué módulos del portal están contratados (`cursos`, `gei`, `empleabilidad`, etc.).
- `plan_linea_meta`: OP1, OP2 u OP3 de la línea Meta. Vacío usa el default del servidor mientras no se asignen planes. Se edita en **Datos y logo**. Un grupo puede pisarlo.
- Branding: `logo_url`, `portal_subtitulo`.

Un estudiante (`Estudiante.cliente`) hereda configuración de drip y gamificación de su organización.

### 4.2 Estudiante

Modelo: `core.Estudiante`

Identidad única por **cédula** y **teléfono WhatsApp** (normalizado con prefijo `57`).

Campos demográficos: nombre, municipio, departamento, género, edad, ubicación detalle.

**Máquina de estados** (`estado_chat`):

| Estado | Significado |
|--------|-------------|
| `ESPERANDO_HABEAS_DATA` | Debe aceptar tratamiento de datos |
| `ESPERANDO_CEDULA` | Validación documento |
| `CONFIRMANDO_DATOS` | Revisa nombre/ubicación |
| `ESPERANDO_CORRECCION_DATOS` | Flujo de corrección activo |
| `ESPERANDO_SELECCION_CURSO` | Elige curso (solo no-B2B o casos especiales) |
| `ESPERANDO_RESPUESTA_MODULO` | Interactúa con lección actual |
| `ACTIVO` | Onboarding completo, curso en marcha |
| `curso_finalizado` | Terminó; interacción limitada |

**Perfil aula:** campo `foto_perfil` (imagen en S3), editable desde `/aprende/estudiante/perfil/`.

### 4.3 Curso

Modelo: `core.Curso`

- Pertenece a un `Cliente` (o `cliente=None` para curso “general” eki).
- `activo`, `orden`, `nombre`, `descripcion`, `emoji` (solo admin; no se muestra en aula académica).
- `visible_en_studio`: aparece en catálogo eki Studio e permite inscripción web.
- `visible_en_aula`: legado interno; el catálogo público ya no vive en `/aprende/`.
- `catalogo_menu`: si el curso es general (`cliente` vacío) y está activo, entra al carrusel de Formación de la línea Meta. Al crear un curso general queda marcado. Desmarcarlo lo esconde. Tope de WhatsApp: 10 tarjetas por carrusel.
- Configuración drip a nivel curso: días entre módulos, etc.
- Relación: `curso.modulos` ordenados por `numero`.

### 4.4 Progreso del estudiante

Modelo: `core.ProgresoEstudiante`

Un registro por par `(estudiante, curso)`:

- `modulo_actual`: en qué módulo está.
- `completado`: curso terminado.
- `paso_actual_modulo`: índice del siguiente microcontenido (si el módulo usa pasos).
- `fecha_ultimo_avance`: usada por drip de días entre módulos.
- `esperando_respuesta_evaluacion_paso`: bloqueado en evaluación de un paso.

Sin `ProgresoEstudiante`, el estudiante no está “inscrito” en el curso.

### 4.5 Campaña

Modelo: `core.Campana`

Mensaje masivo o de bienvenida hacia un segmento de estudiantes:

- `curso_destino`: curso que se asigna al responder (clave en B2B).
- `fecha_programada`, estado, plantilla Twilio.
- Logs en `EnvioLog`.

En flujo B2B moderno, la campaña **define el curso** sin menú 1-2-3.

### 4.6 Grupos de estudiantes

Modelo: `core.models_extras.GrupoEstudiantes`

Agrupa estudiantes para campañas, drip por lista, o reportes. Admin: `/admin/core/grupoestudiantes/` (atajo en índice admin).

`plan_linea_meta` en **Información del Grupo**: vacío hereda el plan del cliente. Un grupo puede ser OP1 y otro OP2 en la misma empresa. Gana el grupo activo más nuevo. Un grupo inactivo no cambia el plan.

---

## 5. Contenido didáctico: curso, módulo, sección, paso

Esta sección es **crítica** para entender qué ve el estudiante en WhatsApp y en el aula.

### 5.1 Módulo (`core.Modulo`)

Unidad didáctica numerada dentro del curso:

- `numero`: entero ≥ 0 (0 = bienvenida/intro).
- `titulo`, `descripcion`.
- `contenido`: texto largo del módulo completo (modo “clásico” sin microcontenidos).
- `video_url` / `video_archivo`: video principal del módulo.
- `archivo_pdf_url` o PDF subido: documento de apoyo.
- `habilitado_desde`: fecha drip del módulo.
- `facilitador_checkpoint`: si requiere intervención humana antes de avanzar.
- `modo_entrega`: cómo se entrega por WhatsApp (contenido único vs pasos).

**Regla práctica:** si configuras **secciones y pasos**, el campo `contenido` del módulo pasa a ser opcional (intro en aula). Si no hay pasos, WhatsApp envía `contenido` + archivos multimedia del módulo.

### 5.2 Sección (`core.SeccionModulo`)

Bloque organizativo dentro del módulo:

- `orden`: 1, 2, 3…
- `titulo`: referencia interna (en aula se muestra al estudiante).
- `activa`: permite despublicar sin borrar.

**En WhatsApp:** cada vez que el estudiante escribe **listo** y el módulo usa microcontenidos, se entrega **una sección completa** (todos sus pasos hasta la siguiente evaluación).

### 5.3 Paso / microcontenido (`core.PasoModulo`)

Granularidad mínima de entrega:

| Campo | Uso |
|-------|-----|
| `orden` | Secuencia dentro de la sección |
| `tipo` | `contenido`, `evaluacion_opciones`, `evaluacion_abierta`, `reto`, `entrega` |
| `contenido` | Texto que lee el estudiante |
| `media_url` | URL pública o S3 del adjunto |
| `eval_opcion_a/b/c/d` | Opciones de evaluación |
| `respuesta_correcta` | Letra A–D |
| `feedback_correcto/incorrecto` | Retroalimentación |
| `requiere_listo_para_avanzar` | Si necesita otro listo tras este paso |

**Subida de archivo en admin:** el formulario `media_file_upload` guarda en S3 y rellena `media_url` automáticamente (`core/admin/cursos.py`).

### 5.4 Archivo multimedia del módulo (`core.models_extras.ArchivoModulo`)

Adjuntos adicionales al nivel módulo (no dentro de un paso):

| Tipo | Uso típico |
|------|------------|
| `video` | Clip explicativo |
| `imagen` / `infografia` | Material visual |
| `pdf` | Guía descargable por WA; en aula solo visor |
| `audio` | Nota de voz / podcast corto |

Prioridad de URL para Twilio: `url_externa` validada o `archivo` en S3 con presigned URL (`get_url_para_envio()`).

### 5.5 Ejemplo pedagógico completo

**Curso:** “Buenas prácticas agrícolas” — 3 módulos.

**Módulo 1 — Introducción**

- Sección 1 “Contexto”
  - Paso 1 (contenido): texto de bienvenida + imagen en `media_url`.
  - Paso 2 (contenido): video YouTube en `media_url`.
- Sección 2 “Evaluación inicial”
  - Paso 3 (evaluación opciones): pregunta + opciones A–D.

El estudiante en WhatsApp:

1. Recibe sección 1 completa (pasos 1 y 2) tras primer **listo**.
2. Escribe **listo** otra vez → recibe paso 3 (evaluación).
3. Responde `A` → feedback y avance.

En el **aula** (si módulo 1 está liberado):

- Ve “Contexto” con textos y visores embebidos (sin descarga).
- Ve la evaluación como texto de referencia (la interacción evaluativa sigue siendo por WA).

---

## 6. Flujo WhatsApp del estudiante

### 6.1 Entrada técnica del mensaje

`core/views.py` ya no existe. Desde el 1 de octubre de 2026 es el paquete `core/views/`. Se movieron las funciones, sin cambiar la lógica. El mapa y las reglas están en `docs/REFACTOR_VIEWS.md`. En producción desde `main-20261001-213708`. Rollback: `main-agentes-fallback-20261001-171500`.

La puerta única es `whatsapp_webhook` en `core/views/entrada.py`.

1. Meta (JSON de Cloud API) o Twilio (form) llegan a `/webhook/whatsapp/`.
2. Meta sigue en `core/views/webhook_meta.py` (`_procesar_meta_webhook`). El menú está en `core/sandbox_menu.py`.
3. Twilio educativo entra a `core/views/webhook_twilio.py` (`_procesar_twilio_webhook`). Nat comercial entra por `core/views/webhook_comercial.py` y, si el flag está activo, encola Celery.
4. Se normaliza el teléfono, se busca o crea `Estudiante` y se registra `WhatsappLog`.
5. Según `estado_chat`, el cuerpo de Twilio sigue siendo **una** función: `_procesar_twilio_webhook_cuerpo` (~3.500 líneas). Partirla por estado (habeas, cédula, confirmación, *listo*, evaluación, certificado) es la Fase 2 y todavía no está hecha.

| Módulo | Qué quedó ahí |
|--------|----------------|
| `entrada.py` | Puerta Meta / Twilio / Nat |
| `webhook_meta.py` | Línea Meta |
| `webhook_twilio.py` | Cuerpo educativo Twilio |
| `webhook_comercial.py` | Entrada Nat y encolado |
| `twilio_transporte.py` | Envío, segmentos, callback de estado |
| `audio.py` | Transcripción (Whisper / Vosk) |
| `media.py` | Proxy y descarga de archivos del módulo |
| `admin_panel.py` | Dashboards y vistas de admin que vivían en el mismo archivo |
| `empleabilidad.py`, `certificados_wa.py`, `ventana_drip.py` | Radar de empleo, acuse de certificado, ventana del curso |
| `__init__.py` | Reexporta los mismos nombres. También `_extraer_texto_archivo_simple` desde Nat: antes `from core.views import` ese nombre fallaba |
| `legacy.py` | Restos que otros módulos todavía importan |

El worker importa `core.views` **dentro** de las tareas (`core/tasks.py`), no al cargar el archivo. `core/bot_comercial/webhook.py` hace lo mismo dentro de dos funciones. No hay ciclo al arrancar Celery.

El avance por *listo* en Twilio usa `_mensaje_indica_listo`. `detect_intent` (`core/intent_detector.py`) sigue buscando la palabra como subcadena (`si`, `seguir`): en la línea Meta, «casi» o «perseguir» pueden salir como `continuar_leccion`. Ese arreglo no iba en el deploy del split.

Archivos de respuesta: `core/intent_detector.py`, `core/response_templates.py`.

### 6.2 Onboarding detallado

```
Mensaje entrante (hola)
    → ESPERANDO_HABEAS_DATA: política de datos + botón/aceptar
    → ESPERANDO_CEDULA: pide documento
    → CONFIRMANDO_DATOS: muestra resumen nombre/ubicación
    → ACTIVO: asignación de curso (campaña B2B o selección)
```

**Corrección de datos:** palabra clave `corregir datos` en cualquier momento → `core/correccion_datos.py`.

### 6.3 Palabra clave listo

`listo` es el **gatillo pedagógico** principal:

- Avanza microcontenidos dentro del módulo.
- Completa módulo y pasa al siguiente (si drip lo permite).
- En B2B reemplaza al menú numérico 1-2-3.

**Excepción P0 (julio 2026):** si hay una evaluación **A–D abierta** (`esperando_respuesta_evaluacion_paso`), *listo* **no** avanza. El sistema pide una letra A–D. Así el certificado conserva peso ante quien paga: no se puede “saltar” la pregunta con listo.

Implementación: intent `continuar_leccion` + `module_steps.py` (`mensaje_eval_exige_letra_ad`).

### 6.4 Módulo CON microcontenidos

`core/module_steps.py`:

1. Lee `progreso.paso_actual_modulo` (índice 1-based).
2. Agrupa pasos de la **siguiente sección** (`entregar_bloque_secciones_desde_paso`).
3. Construye mensajes con `[MULTI_MSG]` y `[MEDIA:url]` para Twilio.
4. Si el último paso es evaluación, cambia estado a espera de respuesta.

### 6.5 Módulo SIN microcontenidos

Se envía:

- Texto `modulo.contenido`.
- Primer archivo multimedia de `ArchivoModulo` + extras en mensajes siguientes.
- Video del módulo si está configurado.

### 6.6 Evaluaciones y gamificación

- **Opciones A–D:** se comparan con `respuesta_correcta`; feedback inmediato; **no saltables con listo** (ver §6.3).
- Tras respuesta incorrecta, el CTA pide otra letra A–D (no *listo*).
- **Pregunta abierta / reto:** puede disparar revisión o puntos manuales.
- Puntos o notas según `Cliente.modo_gamificacion` (`core/gamificacion_modo.py`).

### 6.6b Recuperación de media (campo)

Si el video/adjunto no llega (3G, Twilio 63019/63021):

1. **Automático:** status callback → reintento 1–2 veces del mismo MediaUrl (`core/media_entrega.py`). No se envían links S3 en el cuerpo.
2. **Manual:** el productor escribe *reenvía video* / *no me llegó el video* → `core/media_recuperacion.py` reenvía el material del módulo **sin avanzar** el progreso.
3. Estado de paquete: `MediaPaqueteEntrega` (`pendiente` → `enviado` → `fallido` → `recuperado`).
4. Política 3G (aviso en admin al subir, no bloqueo duro): ~25 MB video / 10 MB audio / 5 MB imagen.

### 6.7 Flujo B2B (sin menú 1-2-3)

`core/flujo_whatsapp_b2b.py`:

- Detecta `estudiante.cliente` activo.
- Si hay campaña con `curso_destino`, inscribe y avanza linealmente.
- Intercepta intents de menú legacy y redirige a mensajes de *listo*.
- Integrado en saludo global y `selector_curso.py`.

**Antes:** estudiante elegía curso con `1`, `2`, `3`.  
**Ahora (B2B):** el curso lo define la campaña; el estudiante solo avanza.  
**Multi-curso (julio 2026):** un mismo cliente puede tener N cursos; un estudiante puede tener N `ProgresoEstudiante`. Si hay **2+ cursos activos**, WhatsApp muestra menú numerado; si hay **1**, no pide menú.

### 6.8 Otros intents frecuentes

| Palabra / intent | Acción |
|------------------|--------|
| `progreso` | Resumen de avance |
| `certificado` | Estado / envío certificado |
| `ayuda` | Soporte / PQRS con contexto |
| `pqrs` | Agente PQRS (`core/pqrs_agent.py`) |
| Dígitos 1-3 | Menú multi-curso o sandbox legacy |

**PQRS vs curso (julio 2026):** el agente puede corregir datos, explicar progreso, reenviar módulo (solo lectura, **sin** avanzar `paso_actual`) o escalar. No secuestra `listo`/`continuar`: al volver al curso se pausa el ticket. Si pedagogía tiene el turno (eval / Darío / facilitadora), PQRS cede.

---

## 7. Drip: liberación temporal de contenido

### 7.1 Qué problema resuelve

En programas con cohortes, el coordinador no quiere que un estudiante consuma todo el curso en un día. El **drip** limita qué módulos están “abiertos” según:

- Calendario (fechas).
- Días de espera tras completar el módulo anterior.
- Listas explícitas de estudiantes habilitados.

### 7.2 Mecanismos

| Mecanismo | Modelo / campo | Comportamiento |
|-----------|----------------|----------------|
| Días entre módulos | `ConfiguracionDripCliente`, curso | Tras completar Mₙ, esperar N días para Mₙ₊₁ |
| Fecha por módulo | `Modulo.habilitado_desde` | No visible hasta esa fecha/hora |
| Override por cliente | `HabilitacionModuloDripCliente` | Fecha distinta por organización |
| Lista por estudiante | `HabilitacionModuloEstudiante` | Solo ciertos estudiantes ven el módulo |
| Flag global lista | `Cliente.drip_modulos_solo_estudiantes_listados` | Restringe a listados |

Código central: `core/drip_schedule.py`.

Funciones clave:

- `modulo_disponible_por_calendario(estudiante, modulo)` → True/False.
- `drip_bloquea_siguiente_modulo(progreso, modulo_completado)` → True si aún no puede abrir el siguiente.
- `max_modulo_alcanzado(progreso)` → mayor número de módulo alcanzado.

### 7.3 Mensaje al estudiante cuando drip bloquea

Si escribe `listo` demasiado pronto, recibe texto del estilo “tu siguiente módulo se desbloquea el [fecha]” (ver `mensaje_bloqueo_avance_siguiente_modulo`).

### 7.4 Drip en el aula virtual

`aprende/acceso_modulos.py` replica la lógica:

1. `modulo_disponible_por_calendario` — calendario y lista blanca.
2. `modulo.numero > max_modulo_alcanzado` — no mostrar futuros (sin lista explícita).
3. `_oculto_por_drip_entre_modulos` — si completó el anterior y drip bloquea, ocultar el siguiente.

**Consecuencia:** el estudiante en aula ve **exactamente** el mismo subconjunto de módulos que podría recibir por WhatsApp.

### 7.5 UI admin de drip

- Vista custom: drip por estudiante (`core/views_drip_estudiantes.py`).
- Inlines en módulo y cliente en Django admin.

### 7.6 Reenganche automático

Celery `reenganche_drip_content_diario` envía recordatorios a estudiantes con módulos recién liberados.

---

## 8. Campañas y comunicación masiva

### 8.1 Tipos

- **Campaña estándar** (`Campana`): mensaje + opcional `curso_destino`.
- **Campaña única** (`CampanaUnica`): flujos especiales one-shot.
- **Campaña B2B** (`CampanaB2B`): variantes corporativas.

### 8.2 Ciclo de vida

1. Operador crea campaña en admin, define segmento (grupo, filtros).
2. Programa `fecha_programada` o envía manual.
3. Celery `enviar_campanas_programadas` (cada 5 min) procesa pendientes.
4. `core/services.py` ejecuta envío vía Twilio; guarda `EnvioLog`.

### 8.3 Portal

Coordinadores ven campañas y métricas de envío en `portal/views.py` (si producto contratado).

### 8.4 Relación campaña → curso → aula

Cuando una campaña asigna `curso_destino`:

1. Se crea `ProgresoEstudiante`.
2. El estudiante empieza módulo 1 por WhatsApp.
3. Si el curso tiene `visible_en_studio=True`, el estudiante puede inscribirse en Studio y estudiar en `/aprende/`.
4. Si solo tiene progreso por campaña (B2B típico), entra directo al aula con **Mis cursos** sin pasar por Studio.

### 8.5 UX admin de campaña (agosto 2026)

El motor de envío no cambió; se ajustó el **lenguaje de producto** para que el admin “lance un curso” en vez de “configurar Twilio” (`core/admin/campanas.py`):

| Antes (técnico) | Ahora (producto) |
|-----------------|------------------|
| Mensaje Twilio | **Mensaje inicial** (bienvenida/arranque; internamente Content SID `HX…`) |
| Plantilla eki (alternativa) | **Plantilla** |
| Estadísticas | **Resultados** |

Además, arriba del change form aparece una **ficha resumen del lanzamiento** (`templates/admin/core/campana/change_form.html`): organización, curso, participantes, mensaje inicial, programación y estado (Borrador / Programada / Enviada). Así el operador siempre sabe qué lanzamiento edita, esté en la pestaña que esté.

---

## 9. Aula virtual (aprende)

Dominio: `aprende.eki.technology`. App Django: `aprende/`. Complemento de WhatsApp; el catálogo e inscripción viven en **eki Studio** (sección 3.4).

### 9.1 URLs completas

**Estudiante**

| Ruta | Descripción |
|------|-------------|
| `/aprende/` | Landing: acceso estudiante vs docente |
| `/aprende/estudiante/login/` | Pegar código emitido tras escribir *aula* en WA |
| `/aprende/estudiante/` | **Mis cursos** (sin catálogo) |
| `/aprende/estudiante/curso/<id>/` | Pestaña **Módulos** del curso |
| `/aprende/estudiante/curso/<id>/tareas/` | Pestaña **Tareas** del curso |
| `/aprende/estudiante/curso/<id>/ranking/` | Pestaña **Ranking** del curso |
| `/aprende/estudiante/modulo/<id>/` | Contenido didáctico del módulo |
| `/aprende/estudiante/tarea/<id>/` | Formulario de entrega de una tarea |
| `/aprende/estudiante/tareas/` | Hub central de todas las tareas pendientes |
| `/aprende/estudiante/biblioteca/` | Multimedia liberada (por curso → módulo) |
| `/aprende/estudiante/perfil/` | Datos, foto, puntos o promedio |

**Docente**

| Ruta | Descripción |
|------|-------------|
| `/aprende/profesor/login/` | Login con usuario portal |
| `/aprende/profesor/` | Cursos de la organización |
| `/aprende/profesor/curso/<id>/` | Gestión de módulos y tareas |
| `/aprende/profesor/modulo/<id>/` | Editar lección simplificada |

**Operaciones eki**

| Ruta | Descripción |
|------|-------------|
| `/admin/aula-web/` | Hub operaciones aula |

### 9.2 Autenticación estudiante

**Contrato (no mezclar puertas ni roles en la misma cookie de `aprende.*`):**

| Puerta | Quién | Cómo entra | Sesión |
|--------|-------|------------|--------|
| **B2B WhatsApp** | Alumno de programa org | Escribe `*aula*` → **solo código** 6 dígitos → login Aprende | `aprende_estudiante_id` + `aprende_auth_via=whatsapp` |
| **Studio** | Cuenta correo (`CuentaAula`) | Login Studio → `/studio/ir-a-aprende/` → handoff (`via=studio`) | misma clave estudiante, `aprende_auth_via=studio` |
| **Docente** | Portal B2B | `/aprende/profesor/login/` | `portal_usuario_id` (limpia la de estudiante) |

WhatsApp **no** usa el handoff de Studio. Son puertas separadas.

**Flujo B2B — sin OTP saliente en frío:**

WhatsApp Business no entrega mensajes de texto libre si el alumno no ha escrito reciente (ventana 24h / plantilla Meta). Por eso **no** enviamos un código desde la web.

1. El estudiante escribe ***aula*** (o *aprende*, *entrar al aula*) al WhatsApp del programa.
2. eki responde **en esa conversación** con:
   - URL de login `/aprende/estudiante/login/`, y
   - código de 6 dígitos (~10 min).
3. Web `/aprende/estudiante/login/`: pegar el código.
4. Sesión: `iniciar_sesion_estudiante` → `cycle_key()` + limpia `portal_usuario_id`.
5. `?next=` solo bajo `/aprende/`.

Código: `aprende/acceso_whatsapp.py`, `aprende/session_auth.py`, hook en `core/views/webhook_twilio.py` (estudiante ACTIVO, palabra *aula*).

**Alternativa correo:** Studio (`CuentaAula`) → handoff firmado `via=studio` (`studio/aprende_bridge.py`). **No mezclar con WhatsApp.**

**Docente:** usuario/contraseña del portal; limpia sesión estudiante.

**Límites del login (P8-b):** cinco intentos fallidos por estudiante, tope por IP y un tope global. Un acierto reinicia el contador del estudiante. El código de WhatsApp es de un solo uso. Con `AULA_LOGIN_REQUIERE_DOCUMENTO` el login pide documento. Si Redis no responde, el login rechaza.

### 9.3 Diseño visual (julio 2026)

- Tipografía académica (serif + sans del base actual de Aprende).
- Estilo sobrio de aula; ranking con **iconos SVG** (trofeo/medalla), no emoji.
- Plantilla base: `aprende/templates/aprende/base.html`.
- Pestañas por curso: partial `aprende/templates/aprende/partials/estudiante_curso_tabs.html`.
- Favicon: cuaderno eki (`static/favicons/aprende*.png`).

### 9.4 Vista de módulo — qué se renderiza

Orden en pantalla (`estudiante_modulo.html`):

1. Aviso: material de consulta en línea, sin descarga.
2. Video principal del módulo (visor embebido).
3. Texto introductorio (`modulo.contenido`) **solo si no hay microcontenidos** (evita duplicar el mismo texto).
4. **Por cada sección:** título + pasos con texto y multimedia.
5. Evaluaciones tipo WhatsApp: opciones sin repetir enunciado largo en web.
6. PDF del módulo (iframe, toolbar oculto).
7. Archivos `ArchivoModulo` (visores embebidos).

**No incluye:** formulario genérico de “documentos del estudiante” en módulo ni en perfil (las entregas formales van por **Tareas**).

Servicios:

- `aprende/contenido_modulo_service.py` — estructura secciones/pasos.
- `aprende/acceso_modulos.py` — drip y visibilidad (misma lógica que WhatsApp).
- `aprende/media_aula.py` — clasifica URL (YouTube, mp4, pdf…).
- `aprende/partials/media_viewer.html` — HTML sin `<a download>`.

### 9.5 Biblioteca

`aprende/biblioteca_service.py` → `biblioteca_agrupada_por_curso_modulo()`:

- Agrega multimedia de módulos **visibles** según drip.
- Agrupa **curso → módulo** (no solo lista plana por curso).
- Misma política de solo visualización embebida.

### 9.6 Tareas académicas

Modelos: `aprende.TareaCurso`, `aprende.EntregaTarea`.

**Flujo estudiante**

1. Desde **Mis cursos** → pestaña Tareas del curso, o hub `/aprende/estudiante/tareas/`.
2. Guía integrada: `aprende/templates/aprende/partials/tareas_guia_estudiante.html`.
3. Abre tarea → sube archivo (máx. 25 MB) → queda en estado pendiente de calificación.

**Flujo docente** (`/aprende/profesor/`)

- Crea tarea vinculada a curso (opcionalmente a módulo).
- Revisa entregas y asigna nota **1–5** con comentario.

**Flujo admin eki**

- Modelo `EntregaTarea` en `aprende/admin.py` con `list_editable` en campo nota (soporte operaciones).

**Drip:** las tareas respetan liberación de módulo (`tareas_visibles_aula` en `aprende/tareas_aula_service.py`). Si la tarea apunta a un módulo no liberado, no aparece.

### 9.7 Ranking competitivo por grupo y curso

Servicio: `aprende/ranking_service.py`. Vista: `/aprende/estudiante/curso/<id>/ranking/`. Partial: `partials/ranking_grupo.html`.

**Requisito:** el estudiante debe pertenecer a un `GrupoEstudiantes` (M2M en `core.models_extras`) con otros participantes del mismo programa.

**Métrica según `Cliente.modo_gamificacion`:**

| Modo | En ranking del curso (aula) | En perfil (aula) |
|------|---------------------------|------------------|
| `calificacion` | Promedio ponderado 1–5 **en ese curso** | Promedio global del grupo |
| `puntos` | **Puntos conseguidos** (`PerfilGamificacion.puntos_totales`) | Igual |
| `desactivado` | Sin pestaña de ranking | Sin UI de juego |

**UI (julio 2026):** podio top 3 con **bloques reales** + SVG de trofeo/medalla (`partials/ranking_icons.svg.html`, `ranking_podium.html`), tabla completa, tarjeta “Tu puesto”. Misma estética en ranking docente (`profesor_curso_ranking.html`). Solo compite con miembros del mismo grupo que tengan progreso en el curso.

### 9.8 Perfil del estudiante

`aprende/perfil_service.py`:

- Edición: nombre, municipio, departamento, género, edad, foto (`foto_perfil` en S3).
- **No editable en aula:** cédula, teléfono (corregir por WhatsApp).
- Gamificación: puntos/nivel/racha o promedio según modo del cliente.
- Sin subida de documentos genéricos; usar **Tareas** para entregas calificables.

### 9.9 Docente en aula

Usa `PortalUsuario` de su organización:

- Solo ve cursos donde `curso.cliente == organización del usuario`.
- Puede crear módulos vía `lesson_service.py` (título, contenido, archivos).
- Califica entregas de tareas desde la vista profesor.
- Para microcontenidos avanzados se recomienda **admin eki**.

### 9.10 Política de descarga de material

| Tipo | ¿Descargable en aula? |
|------|------------------------|
| Video/PDF/imagen del curso | **No** — solo visor embebido |
| Entrega de tarea | Sí — flujo académico formal |

**Limitación:** URLs S3 directas pueden copiarse manualmente; protección fuerte requiere proxy con URLs firmadas (roadmap).

### 9.11 Relación Aula ↔ Studio

```
Studio (descubrir + inscribir)          Aula (estudiar)
studio.eki.technology/studio/    →    aprende.eki.technology/aprende/
         │                                      │
         └─ visible_en_studio ─ ProgresoEstudiante ─┘
```

Tras inscripción en Studio, redirección o enlace a **Mis cursos** en el aula. Cursos B2B asignados por campaña aparecen en el aula sin pasar por Studio.

---

## 10. Portal B2B (app)

### 10.1 Autenticación y sesión

- Usuario Django + modelo `PortalUsuario`.
- Sesión: `portal_usuario_id`.
- `SuscripcionMiddleware` bloquea acceso si `Cliente` tiene suscripción vencida (excepto login, recuperar, página vencida).
- **Recuperar contraseña** (julio 2026): `/portal/recuperar/` → email con token Django → confirmar. Requiere `User.email`. Código: `portal/password_reset.py`.
- Primer acceso: `/portal/primer-acceso/` si `debe_cambiar_credenciales`.

### 10.2 Productos por cliente

`portal/capabilities.py` lee `Cliente.portal_productos`:

| Producto | Funcionalidad (resumen) |
|----------|-------------------------|
| `cursos` | Métricas de avance, estudiantes, campañas, conversaciones |
| `gei` | Inventario GEI: fichas de finca, balance de emisiones, export Excel — ver [§10.5](#105-qué-es-gei-qué-es-nat) |
| `nat` | Agente comercial WhatsApp: catálogo, asesoría, RAG — ver [§10.5](#105-qué-es-gei-qué-es-nat) |
| `empleabilidad` | Códigos geo, aliados laborales, métricas territoriales |

### 10.3 Pantallas principales

- **Inicio** (`/portal/dashboard/`): estado del programa, “requiere atención hoy”, comparativa mensual, actividad reciente. Nombre de menú: **Inicio** (no “Dashboard”).
- **Estudiantes:** búsqueda, timeline, export Excel.
- **Cursos:** progreso por módulo, vista flujo (`curso_flujo_service.py`) — lectura; abrir semana/whitelist sigue en admin eki.
- **Campañas:** historial y detalle.
- **Conversaciones:** inbox WhatsApp simplificado.
- **GEI** (`/portal/gei/`): inventario de emisiones, completitud de fichas, gráficos, export — si el cliente tiene producto `gei`.
- **Nat** (`/portal/nat/`): sesiones comerciales, catálogo de productos, escalamientos HITL — si el cliente tiene producto `nat`.
- **Empleabilidad:** mapas y métricas (`portal/empleabilidad_metricas.py`).
- **Certificados:** listado + verificar + descargar + **Exportar CSV**.
- **Suscripción** (`/portal/suscripcion/`): vence, días restantes, cupos, renovar WA, % media fallida.
- **Centro de Éxito** (`/portal/retencion/` — menú lateral **Centro de Éxito**): responde ¿quién está en riesgo?, ¿por qué abandona?, ¿qué hacer hoy?
  - Semáforo de riesgo 🟢🟡🔴 + conteos (no listas de miles).
  - Explicación por estudiante + probabilidad estimada de terminar.
  - Mapa de abandono por módulo y, con telemetría, por paso/media.
  - Embudo vivo + embudo clásico, curva día 1–30, cohortes mensuales.
  - WhatsApp Health, vs promedio eki, recomendaciones.
  - **Riesgo de inactividad** (semáforo y recomendaciones). El beat de las 09:00 no envía mientras `REENGANCHE_INACTIVOS_ENABLED` sea false — ver §15 y §17.
  - **Consultor de retención** (`POST /portal/retencion/agente/`): agente del portal, **aparte de Nat**.
  - Ver detalle en [§15](#15-retención-y-centro-de-éxito-del-programa).
- **Gamificación:** ranking y métricas de puntos/notas.
- **Perfil organización:** branding (`portal/branding.py`).
- **Usuarios:** cupos (consulta); seats nuevos vía eki/admin.
- **Guía EKI:** FAB + panel de ayuda por ruta (partials `help_assistant_script.html`).
- **Tema:** toggle claro/oscuro con tokens de marca (fills morados estables; acentos verde/azul en stats y estados).

### 10.4 Branding

El coordinador sube logo y subtítulo; el portal muestra identidad del cliente. Validación: `portal/branding.py` → `branding_portal_completo()`.

### 10.5 ¿Qué es GEI? ¿Qué es Nat?

Son **módulos opcionales** del portal B2B. Se activan por organización en Admin → Cliente → campo `portal_productos` (lista separada por comas, ej. `cursos,gei,nat`). Si un módulo no está contratado, el menú del portal no lo muestra.

#### GEI — Inventario de gases de efecto invernadero

| | |
|---|---|
| **Siglas** | GEI = Gases de Efecto Invernadero |
| **Para qué sirve** | Recolectar datos de la finca del productor (área, cultivos, fertilizantes, combustible, residuos, etc.) y calcular un **balance de emisiones** útil para reportes, trazabilidad y programas de clima. |
| **Canal** | **WhatsApp**. En la línea Meta puede abrir el formulario nativo (*Llenar ficha*) si hay `WHATSAPP_BUSINESS_ACCOUNT_ID`. Si no abre, las preguntas van **una por una** en el chat. Mientras la sesión está abierta, ese hilo tiene prioridad sobre el tutor. Ver [§26.6](#266-ficha-preserva--gei). |
| **Dónde se guarda** | Modelo `FichaGEI` (app `formulario`), una ficha por productor/curso. Pasos configurables en Admin → Formulario → Tipos de formulario. |
| **Qué ve el coordinador** | Portal → **Inventario GEI**: total de fichas, % completitud, gráficos, filtros por curso/fecha, **export a Excel**. |
| **Relación con cursos** | Suele dispararse al llegar a un módulo concreto del curso (ej. módulo de balance). No es un chat libre: es recolección **estructurada** de variables. |
| **Doc técnica** | `docs/INSTRUCTIVO_EKI_RECOLECCION_GEI.md` |

**En una frase:** GEI es el módulo de **recolectar datos de finca por WhatsApp** y entregar **métricas y export** al cliente B2B — el mismo patrón que se puede reutilizar para otros formularios estructurados en el futuro.

#### Nat — Agente comercial (ventas y asesoría agrícola)

| | |
|---|---|
| **Nombre** | **Nat** (configurable por cliente: `nombre_bot` en Admin → Cliente, ej. Nat, Nati, Aliada) |
| **Para qué sirve** | Atender por WhatsApp a **productores o clientes finales** con asesoría agrícola y **recomendación de productos** del catálogo de la organización (insumos, servicios, etc.). |
| **Canal** | **WhatsApp en línea comercial** distinta a la de cursos: cada organización puede tener su `numero_whatsapp_nat`. El webhook identifica al cliente por el número destino (`To`). |
| **Cómo responde** | IA + **RAG** (Biblioteca portal; `DocumentoRAGComercial` legacy) + **ProductoCatalogo** (recomendaciones comerciales) + **ProductoComercial** (precios SKU). Extrae contexto agronómico (cultivo, plaga, región). **Plan B:** si la org no tiene catálogo (o ninguna ficha encaja), orienta con manejo + principio activo/fórmula genérica usando biblioteca, Agrosavia o **web técnica Colombia** — sin inventar marcas ni precios. El webhook enruta por `To`: línea global, sandbox o `Cliente.numero_whatsapp_nat`. |
| **Qué ve el coordinador** | Portal → **Agente Nat**: sesiones activas, productos en catálogo, conversaciones recientes, escalamientos **HITL** (preguntas candidatas a validar como conocimiento), enlace a PQRS comercial. |
| **Diferencia con el tutor del curso** | El tutor enseña el **módulo** del programa formativo. Nat **asesora y, si hay catálogo, recomienda** el portafolio comercial; sin catálogo aplica Plan B (orientación técnica + web). |
| **Admin** | `core/admin/commercial.py` — catálogo, documentos RAG, sesiones comerciales, metas. |

**En una frase:** Nat es la **agrónoma de bolsillo por WhatsApp** de la organización: conversación libre, catálogo cuando existe, y Plan B (manejo/fórmula + web) cuando aún no hay productos cargados.

#### Comparación rápida

| | **GEI** | **Nat** |
|---|---------|---------|
| Objetivo | Datos estructurados + balance | Asesoría + recomendación comercial |
| Interacción | Preguntas secuenciales fijas | Chat conversacional |
| Usuario típico | Estudiante en curso (productor en formación) | Productor o cliente de la cooperativa/distribuidor |
| Salida principal | Ficha + Excel + métricas de completitud | Sesiones + catálogo + escalamientos |
| App Django | `formulario` | `core` (comercial) + `agents_commercial` |

---

## 11. Admin operaciones

### 11.1 Package `core/admin/`

Tras refactor junio 2026, el monolito `core/admin.py` se dividió en:

| Archivo | Gestiona |
|---------|----------|
| `clientes.py` | Organizaciones, suscripción, drip global |
| `cursos.py` | Cursos, módulos, secciones, pasos, archivos |
| `estudiantes.py` | Estudiantes, acciones masivas, envíos |
| `campanas.py` | Campañas y logs |
| `certificados.py` | Plantillas PDF, envío masivo |
| `grupos.py` | Grupos, ArchivoModulo global |
| `gamificacion.py` | Perfiles, badges, ajustes |
| `commercial.py` | Bot Nat comercial, RAG, catálogo de productos |
| `sistema.py` | Configuración técnica |

### 11.2 Vistas admin custom (`core/urls/admin_urls.py`)

| URL | Función |
|-----|---------|
| `/admin/` | Inicio ejecutivo (Unfold `DASHBOARD_CALLBACK`) |
| `/admin/dashboard/` | Analítica unificada (tabs) |
| `/admin/dashboard/?tab=retencion` | Centro de Éxito (admin) |
| `/admin/dashboard/?tab=commercial` | Nat / comercial |
| `/admin/dashboard/?tab=ai_ops` | IA y Twilio |
| `/admin/copiloto/` | Redirect al chat del header (`?copiloto=1`) |
| `/admin/drip-estudiantes/` | Drip por persona |
| `/admin/aula-web/` | Publicación aula |
| `/admin/envio-certificados/` | Cola certificados |
| `/admin/conversaciones/` | Inbox staff |
| `/admin/cobertura/` | Mapa Colombia |
| `/admin/infra/` | Salud Celery / Redis / S3 / EB |
| `/admin/knowledge-studio/` | HITL RAG Nat |
| `/admin/ai-ops/eventos/` | EventoIA + replay |
| `/admin/territorio-alertas/` | Señales territoriales |
| `/admin/module-builder/<id>/` | Builder de módulo WA |
| `/admin/curso/<id>/course-engine/` | Generación media IA |
| `/admin/curso-nuevo/` | Alta de curso (wizard) |
| `/admin/calendario/` | Campañas programadas |
| `/admin/push-estudiantes/` | Push WA puntual |
| `/admin/instrucciones/` | Manual interno del admin |

### 11.3 Unfold (tema admin)

Tema visual del admin con **Unfold** (`mvp_project/unfold_admin.py` → dict `UNFOLD`): navegación, tabs de fieldsets, `actions_detail`, estilos/scripts eki inyectados (`STYLES` / `SCRIPTS`). Doc oficial y guía de cambios solo-admin: `docs/EKI_UNFOLD_ADMIN.md`.

Pin: **django-unfold 0.91.x** (Python 3.11 de EB). Primary = morado eki; los skins Cielo/Oscuro pisan `--color-primary-*` en CSS.

### 11.4 Flujo recomendado para equipo de contenido

1. Crear/editar **Cliente** y verificar productos portal.
2. Crear **Curso** activo (`/admin/curso-nuevo/` o alta clásica); marcar **Publicado en eki Studio** si quieres catálogo web.
3. Por cada **Módulo**: Module Builder (secciones → micros → media) **o** admin clásico. Publicar WA (`publicado_wa`) cuando el campo pueda recibirlo.
4. Course Engine opcional para generar video/infografía/podcast; ops publica el artefacto en el paso.
5. Probar con estudiante de prueba en WhatsApp (gate media: HEAD + `media_wa_apto`).
6. Verificar en `aprende.eki.technology` con mismo estudiante.
7. Ajustar drip antes de abrir cohorte real. Campaña HSM con Content SID `HX…` y variables `{{1}}` secuenciales.

### 11.5 Inicio ejecutivo (`/admin/`)

El Inicio **no** es la analítica profunda. Es el pulso del día:

- Saludo formal por hora local (`Buenos días/tardes/noches, {nombre}`).
- 5 KPIs: estudiantes activos, certificados, campañas, avance medio (solo módulos **publicados WA**), empresas. El `% vs ayer` **no se inventa** si no hay base (ayer = 0 → sin delta).
- **Campañas en 7d** = campañas con `EnvioLog` en estado `ENVIADO` (no `fecha_creacion` de la ficha).
- Mapa Leaflet de cobertura (todos los estudiantes, `global=1`).
- Actividad reciente (`EventoIA` o telemetría de aprendizaje).
- Señales eki + alertas 24h (63019/63021, media en riesgo, infra).
- Grafo **Ecosistema eki**: Studio y Aprende son productos aparte (Studio **sin cable** a Aprende). Perspectiva suave (`rotateX(5deg)`) para que las burbujas se lean.
- Copiloto (cajón del header) y atajos.

Código: `core/views/admin_panel.py` (hub de vistas admin), `core/admin_vistas/views_admin_panel.py` (snapshot Inicio), `templates/admin/partials/eki_panel_exec.html`, `static/admin/css/eki_admin_unfold.css`.

### 11.6 Tonos Cielo / Marca / Oscuro

Dropdown `palette` en la barra superior. Persiste en `localStorage` (`eki-admin-tone`). Keys internas: `manana` / `tarde` / `noche`.

| Label UI | Key | Skin |
|----------|-----|------|
| **Cielo** | `manana` | Azul operativo. Tokens `--color-primary-*` azules. **No** recolorea todos los `<a>` (eso tapaba texto blanco del sidebar). |
| **Marca** | `tarde` (default) | Lavanda eki `#9A6CAC`. |
| **Oscuro** | `noche` | Carbón + clase Unfold `dark`. |

Código: `templates/unfold/helpers/eki_tone_switch_dropdown.html`, `static/admin/css/eki_admin_tones.css`, `static/admin/js/eki_admin_tones.js`.

No volver a labels Mañana/Tarde/Noche. No inventar una 4ª paleta.

### 11.7 Copiloto ops

Chat flotante en el header (no es una pestaña, no es Nat, no es eki.ia del aula).

- Pregunta JSON: `POST /admin/copiloto/ask/`.
- Si hay `OPENAI_API_KEY` usa el modelo copiloto; si no, reglas + snapshot.
- El snapshot incluye pulso WA 24h, códigos Twilio, programas vitrina, HSM, flag Module Builder, rutas de Inicio vs Analítica, Knowledge Studio pendiente.
- Canon: `core/copiloto_ops.py` (`CANON_OPS`). Tests: `core/tests_copiloto_ops.py`.

### 11.8 Module Builder y Course Engine

**Dirección de producto:** el Builder actual es legado temporal. El constructor oficial de
cursos, sus fases y la futura autoría en portal se definen en
`docs/PLAN_CONSTRUCTOR_CURSOS_EKI.md`.

**Module Builder WA** — `/admin/module-builder/<id>/` para armar **secciones + microcontenidos** (miniaturas, drag por rieles, anti-intercalado en servidor).

- Flag `EKI_MODULE_BUILDER_BETA`: **local ON**, **prod OFF** salvo env `=1` (o `?builder=1` como superusuario). Allowlist `EKI_MODULE_BUILDER_CURSOS` default `*` (puede abrir Builder por curso aunque el flag global esté OFF).
- Drip / fechas / agentes **siguen en el admin clásico**.
- Código: `core/views_module_builder.py`, `core/module_builder.py`, `static/admin/{css,js}/module_builder.*`. Doc: `docs/MODULE_BUILDER_WA.md`.

**Course Engine** — `/admin/curso/<id>/course-engine/`. Genera video / infografía / podcast con IA; ops lo publica en `PasoModulo`. No es eki Studio. Doc: `docs/COURSE_ENGINE_LOCAL.md`, `docs/COURSE_ENGINE_CURSO_MIXTO.md`. Chip de costos en el nav.

### 11.9 Analítica y métricas honestas

`/admin/dashboard/` (default tab **Cursos y avance**). No duplicar el pulso de Inicio.

Definiciones (skill Data; no negociar a la ligera):

| Concepto | Definición |
|----------|------------|
| **Inscrito** | `ProgresoEstudiante` en el filtro (org/curso/grupo/fechas) |
| **Activo N días** | Última actividad WA o `fecha_ultimo_avance` dentro de N días |
| **Listo** | INCOMING cuyo cuerpo normalizado es `listo` / `continuar` (o telemetría de avance). **No** proxy `n_mods > 0` |
| **Embudo curso** | Acumulado: inscritos → onboarding → empezaron → alcanzó Mn → certificado |
| **Posición hoy** | Un bucket por persona. **No** es embudo de conversión |
| **Envío campaña OK** | `EnvioLog.estado` `ENVIADO` (el código **no** escribe `exitoso`) |
| **Fallo WA** | `failed` / `undelivered` / `ERROR` (Twilio + error interno) |

Si un % puede ser **>100%**, el copy **no** dice “continúan / de los anteriores”. KPI del Inicio sin base → sin delta, no un 100% inventado.

### 11.10 Knowledge Studio, AI Ops y territorio

- **Knowledge Studio** `/admin/knowledge-studio/`: candidatas de conversación Nat → humano aprueba → RAG.
- **AI Ops** `/admin/ai-ops/eventos/`: `EventoIA` + replay por `trace_id`.
- **Territorio** `/admin/territorio-alertas/`: señales agregadas (sin PII en el agregado).
- **Nat** no vive en este admin como “chat”: vive en WhatsApp. Ficha Cliente → instrucciones extra; clima Open-Meteo; foto de cultivo.

**Campañas** y **Certificados** (UX agosto 2026) — ver [§8.5](#85-ux-admin-de-campaña-agosto-2026) y [§13.4b](#134b-biblioteca-de-plantillas-en-admin-agosto-2026).

---

## 12. Gamificación

### 12.1 Modos (`Cliente.modo_gamificacion`)

| Modo | Métrica principal | Uso |
|------|-------------------|-----|
| `puntos` | `PerfilGamificacion.puntos_totales` | Ranking por puntos |
| `calificacion` | Promedio ponderado 1–5 | Ranking por nota |
| `desactivado` | — | Sin UI de juego |

### 12.2 Eventos que suman puntos/nota

- Respuesta correcta en evaluación de paso.
- Completar módulo (según pesos `peso_gamificacion_reto`, etc.).
- Retos y preguntas abiertas calificadas.

Modelos: `core/gamificacion.py` (`PerfilGamificacion`, `Badge`, `EvaluacionNotaGamificacion`).

### 12.3 Dónde ve el estudiante su estado

- WhatsApp: mensajes de refuerzo ocasionales.
- **Aula → Mi perfil:** puntos, nivel, racha o promedio.
- **Aula → curso → Ranking:** posición frente al grupo en ese curso (si gamificación activa y hay grupo).

### 12.4 Ranking en el aula

Ver sección [9.7](#97-ranking-competitivo-por-grupo-y-curso). El admin debe asignar estudiantes a un `GrupoEstudiantes` para que el ranking tenga sentido.

### 12.5 Ajuste manual

Admin gamificación permite corregir puntos y resetear rachas (soporte a coordinadores).

---

## 13. Certificados y verificación

### 13.1 Generación

- `core/certificado_service.py` — cursos virtuales WhatsApp.
- `core/certificado_presencial_service.py` — eventos presenciales.
- Plantillas en `PlantillaCertificado` con modo diseño configurable.
- **Artefactos (julio 2026):** siempre **PNG** (WhatsApp) + **PDF** derivado + **SHA-256** del PNG. Organización emisora = `Cliente.nombre` (no el contacto).
- Menciones tipo “Con Distinción…” **desactivadas** en verify/WA.

#### Plantilla imagen con marcadores RGB (modo `imagen`)

En Canva/Photoshop coloca manchas de **color puro** (sin degradado):

| Color | RGB | Dato |
|-------|-----|------|
| Gris | `(128,128,128)` | Nombre |
| Rojo | `(255,0,0)` | Cédula |
| Amarillo | `(255,255,0)` | Fecha de emisión (hoy; **opcional**) |
| Azul | `(0,0,255)` | QR de verificación |

Tamaños automáticos: nombre ~56px · cédula ~30px · fecha ~26px · QR 130px.  
Código: `core/utils_certificados.py`. Instrucciones también en Admin → Plantillas de certificado. Manual ampliado: `GUIA_CERTIFICADOS_QR.md`.

### 13.2 Envío

- Admin `/admin/envio-certificados/` o automático al completar.
- WhatsApp envía **imagen PNG** (Twilio media); el PDF es para descarga/verify/portal.
- Smoke: `python manage.py smoke_certificado_envio --telefono 57… --force`.
- Auditoría: `auditar_certificados_twilio` management command.

### 13.3 Verificación pública

- **URL canónica del QR:** `https://certificados.eki.technology/verificar-certificado/<codigo>/`
- Base configurable: `CERTIFICADO_VERIFICACION_BASE_URL` / `CERTIFICADOS_PUBLIC_URL` (no usar `admin.*`).
- Página HTML (válido / no válido / anulado) + API JSON en `/api/certificados/verificar/`.
- Metadatos: estudiante, curso, **organización**, documento enmascarado, fechas, horas estimadas, código, **integridad SHA-256**, botones **Descargar PDF** / Ver imagen.
- Descarga: `/descargar-certificado/<codigo>/`.
- Compatibilidad: `/verificar/?code=…` redirige a la URL por código.
- Demo prod: `eki-DEMO-PRUE-BA01`.
- Los QR antiguos apuntando a Netlify **no** se recuperan solos; regenerar PDF/imagen si hace falta.

### 13.4 Portal B2B

- `/portal/certificados/` — listado, filtrar por curso, verificar, descargar, **Exportar CSV**.
- Emitir/anular masivo desde portal = bonus futuro (hoy ops/admin).

### 13.4b Biblioteca de plantillas en admin (agosto 2026)

`PlantillaCertificadoAdmin` (`core/admin/certificados.py`) se acerca a una **biblioteca**, sin rehacer el editor (que conserva la vista previa lateral):

- **Miniatura** del certificado en el listado (reconocer una plantilla de un vistazo).
- **Usada en X cursos** — visibilidad de impacto antes de editar/eliminar.
- **Duplicar** — acción de lista + botón en detalle (`actions_detail` Unfold); la copia no queda marcada como predeterminada.
- **Generar certificado de prueba** — descarga PNG con datos demo o de un estudiante real (ruta `prueba-descarga/`), para validar el archivo final y no solo la vista previa.
- Marcadores explicados con caja clara (`[Nombre]`, `[Cédula]`, `[Fecha]`, `[QR]`) además del mapa de colores RGB.

Distinción conceptual reforzada: **plantilla** (diseño reutilizable) ≠ **certificado emitido** (documento de un estudiante con QR/verificación).

### 13.5 Criterios de elegibilidad

Típicamente: curso completado + nota mínima si gamificación activa + módulos requeridos completados (`nota_minima_certificado` en cliente/curso).

---

## 14. Empleabilidad y formularios externos

### 14.1 Códigos de empleabilidad

Estudiante puede enviar código geo por WhatsApp (`esperando_codigo_empleabilidad`). Vincula ubicación laboral para métricas del portal.

### 14.2 Enlaces externos

`EnlaceFormularioExterno` — URLs a Google Forms u otras con validación de respuesta (`core/form_externo_service.py`).

### 14.3 Portal empleabilidad

`portal/templates/portal/empleabilidad.html` + `portal/empleabilidad_metricas.py`.

Documentación de campo: `docs/EMPLEABILIDAD_GEO_WHATSAPP_PORTAL.md` (si existe en repo).

### 14.4 GEI (inventario de emisiones)

Módulo de recolección de datos de finca y balance GEI. Resumen conceptual en [§10.5](#105-qué-es-gei-qué-es-nat). Operación detallada: `docs/INSTRUCTIVO_EKI_RECOLECCION_GEI.md`. Portal: `/portal/gei/`. Admin: Formulario → Tipos de formulario, Fichas GEI.

---

## 15. Retención y Centro de Éxito del Programa

**Panel B2B** `/portal/retencion/` (menú lateral **Centro de Éxito**). Requiere módulo `cursos` en `portal_productos`. Desplegado en prod (`main-20260720-172516`); migración telemetría `0122` aplicada en predeploy.

**También en Admin** (`admin.eki.technology`): Dashboard Eki → pestaña **Centro de Éxito** (`/admin/dashboard/?tab=retencion`) — misma visual y consultor (`POST /admin/retencion/agente/`). Elija organización y Aplicar.

Objetivo de producto: ayudar al coordinador a responder tres preguntas — ¿quién está en riesgo?, ¿por qué abandona?, ¿qué hacer hoy? — no solo medir inscritos/completados.

> **Nat es otro agente.** El consultor de retención del Portal es independiente del bot comercial/agro Nat.

### 15.1 KPIs clásicos

| Indicador | Definición |
|-----------|------------|
| Inscritos | Registros en `ProgresoEstudiante` (filtros curso/grupo/fechas) |
| Activos | Sin completar curso y con actividad en últimos **7 días** (`fecha_ultimo_avance` o WhatsApp entrante) |
| Inactivos | Inscritos no completados sin actividad reciente |
| Certificados | `Certificado` emitido por estudiante/curso |
| Tiempo promedio abandono | Días desde última actividad (solo inactivos) |
| Módulo mayor abandono | Transición M→M+1 con más estudiantes que completaron M pero no M+1 |
| Tiempo promedio módulo | Media de días entre completados consecutivos |

La inscripción sola (`fecha_inicio`) **no** cuenta como actividad.

### 15.2 Score de riesgo y predicción

Cada estudiante en curso recibe un **score 0–100** y semáforo:

| Nivel | Score | Uso |
|-------|-------|-----|
| 🟢 Bajo | &lt; 35 | Ritmo OK |
| 🟡 Medio | 35–64 | Vigilar |
| 🔴 Alto | ≥ 65 | Contactar hoy |

Señales (heurística v1): días sin actividad, no abrió módulo, % completado vs promedio del grupo, recordatorios WhatsApp sin respuesta (~72 h), edad 50+ con pausa, módulo donde se detuvo. Completados → riesgo bajo.

**Probabilidad de terminar** = estimación derivada del score y el avance (no modelo ML aún).

### 15.3 Explicación + recomendaciones + agente

- Por persona en riesgo alto: viñetas *por qué* + recomendación (audio / reenganche / etc.).
- Bloque **Recomendaciones** del programa (módulo pico de abandono, curva, cohortes, vs promedio eki).
- **Consultor de retención** en el mismo panel: `POST /portal/retencion/agente/` — usa OpenAI si hay `OPENAI_API_KEY`, si no responde con reglas sobre el mismo JSON analítico.

### 15.4 Mapa, embudo vivo, curva, cohortes, WhatsApp Health, comparativa

| Pieza | Qué muestra |
|-------|-------------|
| Mapa de abandono | Por módulo: completaron / desertan hacia el siguiente |
| Embudo vivo | Inscritos → entraron hoy → leyeron → interactuaron → listo → evaluación → continuaron → finalizaron |
| Embudo clásico | Onboarding → módulos → certificados |
| Curva | % retenidos días 1 / 5 / 10 / 15 / 30 |
| Cohortes | Por mes de inscripción: tasa fin. y deserción + insight |
| Vs promedio eki | % certificación del filtro vs promedio anonimizado plataforma |
| WhatsApp Health | Hora/días favoritos, tiempo respuesta, muestras alto riesgo |
| Automatizaciones | Reglas *si → entonces* sugeridas. El beat de las 09:00 existe; el envío sale solo con `REENGANCHE_INACTIVOS_ENABLED=true` |

### 15.5 Implementación

- `portal/retencion_service.py` → `analitica_retencion_portal()`
- `portal/centro_exito.py` → score, mapa, curva, cohortes, WA health, recomendaciones
- `portal/agente_retencion.py` → consultor (IA o reglas)
- Portal: `/portal/retencion/` · agente: `/portal/retencion/agente/`
- Plantilla: `portal/templates/portal/retencion.html`
- Tests: `portal/tests_retencion.py`
- Detección de inactivos en el portal: `core/conversacion/seguimiento_proactivo.detectar_estudiantes_inactivos`.
- Envío: `core.tasks.reenganche_inactivos_diario` a las 09:00 (`America/Bogota`). Con `REENGANCHE_INACTIVOS_ENABLED` en false (default) devuelve 0.

Pendiente de producto: más reglas desde el panel y ML de predicción. Prender el flag es decisión de ensayo, no de este documento.

### 15.6 Telemetría de aprendizaje

Modelo `EstudianteEventoAprendizaje` + `core/telemetria.registrar_evento()`.

| Evento | Cuándo se escribe |
|--------|-------------------|
| `contenido_enviado` | Entrega de bloque/paso (`module_steps.entregar_bloque…`) |
| `listo_recibido` | Intent `continuar_leccion` (anti-dup OK) |
| `evaluacion_respondida` | Eval de paso OK / mini-examen módulo |
| `modulo_iniciado` | Primer bloque del módulo (idx=1) |
| `modulo_completado` | Signal `post_save` de `ModuloCompletado` (created) |
| `recordatorio_enviado` | Celery drip (`reenganche_drip_content_diario`). Inactivos solo si `REENGANCHE_INACTIVOS_ENABLED` está prendido |
| `recordatorio_respondido` | Tras un `listo` si había recordatorio reciente |
| `media_entregada` / `media_fallida` | Callback status Twilio |

El panel usa telemetría para **mapa por paso/media** y para **recordatorios ignorados** (con fallback a heurística WhatsApp).

Archivos: `core/telemetria.py`, `core/signals_telemetria.py`, migración `0122_estudiante_evento_aprendizaje`.

---

## 16. Integraciones (Twilio, S3, IA)

### 16.1 Twilio WhatsApp

- Envío: `core/utils.enviar_whatsapp_twilio` / `core/whatsapp_service.py`.
- Plantillas Content API para mensajes HSM aprobados.
- Media: URLs regionales S3 + prep (`core/twilio_media.py`); status callback → reintento auto (`core/media_entrega.py`).
- Errores típicos campo: **63019 / 63021 / 63005** → reintento; si agota, *reenvía video*.
- Variables: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`, `TWILIO_STATUS_CALLBACK_URL`.
- Inactividad: `DIAS_INACTIVIDAD_REENGANCHE` (default 7), `REENGANCHE_INACTIVOS_LIMITE`, `REENGANCHE_INACTIVOS_COOLDOWN_DIAS` y `REENGANCHE_INACTIVOS_ENABLED` (default false). La tarea de las 09:00 no envía con el flag apagado. Media: `MEDIA_REINTENTOS_AUTO` (default 2).

### 16.2 AWS S3

- Bucket: `eki-produccion`, región `us-east-2`.
- `DEFAULT_FILE_STORAGE = storages.backends.s3boto3.S3Boto3Storage` en producción.
- Rutas típicas: `modulos/`, `videos/lecciones/`, `certificados/generados/`, `aprende/entregas/`, `estudiantes/avatars/`.
- Certificados suben con boto3 directo (ACL public-read) para que Twilio pueda GET.

### 16.3 IA generativa

Detalle de modelos, cupos y fallback: [§26.5](#265-asesoría-nat-lina-profe-ia-y-ventas).

- **Línea Meta:** Nat, Lina, Profe IA y Ventas (`core/sandbox_agentes.py` + webhook de Nat). Chat en `gpt-5-mini`. Nat técnico en `gpt-5`. Si el modelo no devuelve texto, segundo intento y luego una respuesta del mismo tema (`core/openai_compat.py`).
- **Tutor del curso** (estudiante en formación): respuestas en flujo de módulo, RAG educativo (`DocumentoRAG` / agentes edu).
- **Nat comercial** (línea WhatsApp de la org): asesoría + catálogo + RAG (`core/nat_router.py`). Identidad en `core/nati.py`. **No** es el tutor ni el Copiloto.
- **Consultor de retención** (portal Centro de Éxito): `portal/agente_retencion.py` — OpenAI o reglas; **no** es Nat.
- **PQRS:** `core/pqrs_agent.py`.
- **Formulario GEI / Preserva:** preguntas en chat, y formulario nativo si el Flow está publicado (`formulario/flow_gei.py`).
- Base conocimientos educativa: señales en `signals_conocimientos` actualizan índice al guardar cursos.

### 16.4 API LXP

`core/api.py` — endpoints JSON para frontend Angular legacy; autenticación por token/teléfono. Ver auditoría para deuda de auth.

### 16.5 Operación de campañas Meta

Estados de `EnvioCampanaMeta`: `PENDIENTE` → `ENVIANDO` → `ENVIADO`, `ERROR`, `ERROR_REINTENTABLE`, `INCIERTO` u `OMITIDO`. `FALLIDO` es histórico y se sigue leyendo.

- El claim es atómico. Un segundo pase no reenvía `ENVIADO` ni `INCIERTO`.
- Pausar y reanudar están en el admin y en `campana_reanudar`. Reenviar solo errores reintentables.
- `META_CAMPANAS_V2_ENABLED` sigue en false hasta el ensayo. El camino viejo no usa este claim.
- Token inválido: `python manage.py meta_token_reset` y no seguir el lote. Detalle operativo en `docs/RUNBOOK.md`.

### 16.6 Costos y límites de IA

- `LLM_PRESUPUESTO_DIARIO_USD` (default 10) degrada la respuesta de modelo al llegar al tope. No bloquea *listo* ni el curso.
- `LINEA_MAX_MSG_MIN` (default 12) es el antiflood por línea.
- `LINEA_META_SOLO_REGISTRADOS` (default true) no abre el modelo a un número desconocido. El onboarding (habeas → cédula) sigue.
- El ledger es `UsoLLM`. No guarda el teléfono en claro.

---

## 17. Tareas en segundo plano (Celery)

### 17.1 Procesos en EB

`Procfile`:

```
web: gunicorn ...
worker: celery -A mvp_project worker
worker_rag: celery -A mvp_project worker -Q rag_index
beat: celery -A mvp_project beat
```

### 17.2 Tareas programadas

| Tarea | Frecuencia | Función |
|-------|------------|---------|
| `enviar_campanas_programadas` | 5 min | Campañas con fecha |
| `sincronizar_plantillas_meta` | 10 min | Estado PENDING/IN_APPEAL de plantillas Meta |
| `generar_reporte_actividad` | Cada hora | Reporte de actividad |
| `reenganche_drip_content_diario` | Diario **08:00** `America/Bogota` | Recordatorios cuando el drip ya liberó el siguiente módulo |
| `limpiar_logs_antiguos` | Diario 02:00 | Limpieza de logs |
| `revisar_infra_advisor` | Cada hora a :15 | Snapshot de infra |
| `correlacionar_alertas_territoriales` | Cada hora a :20 | Cluster territorial y reintento del data lake |
| `procesar_twilio_webhook_async` | Bajo demanda | Webhook educativo sin bloquear Gunicorn |
| `procesar_bot_comercial_webhook_async` | Bajo demanda | Nat, si `NAT_WEBHOOK_CELERY_ASYNC` está activo |
| `procesar_sandbox_meta_async` | Bajo demanda | Línea Meta, si `SANDBOX_CELERY_ASYNC` está activo |
| `generar_certificado_async` | Bajo demanda | Generación de diploma en background |

Horario en `mvp_project/celery.py`. `reenganche_inactivos_diario` está a las 09:00 y no envía si `REENGANCHE_INACTIVOS_ENABLED` es false. El drip de las 08:00 sigue aparte. El Centro de Éxito muestra el riesgo en el portal aunque el flag esté apagado.

### 17.3 Cuándo importa

Si el estudiante “no recibió campaña a la hora exacta”, revisar worker + beat en EB (no solo Gunicorn web).

---

## 18. Infraestructura y despliegue

### 18.1 Entornos

| Entorno | BD | Media |
|---------|-----|-------|
| Producción EB | RDS PostgreSQL | S3 |
| Local con VPN | RDS | S3 |
| Local sin VPN | SQLite desactualizado | S3 o local |

### 18.2 Deploy estándar

```powershell
cd ruta\eki_mvp
.\scripts\eb_precheck_main.ps1
.\scripts\eb_deploy_main.ps1
```

El script etiqueta versión `main-YYYYMMDD-HHMMSS`, sube el archivo de `HEAD` (`.elasticbeanstalk` con `sc: git`: lo que no está commiteado no sube) y ejecuta el hook de migraciones. El deploy del paquete `core/views/` es `main-20261001-213708`. Rollback de ese corte: `eb deploy eki-prod-final --version main-agentes-fallback-20261001-171500`.

### 18.3 Migraciones recientes relevantes

| Migración | Cambio |
|-----------|--------|
| `core/0113_curso_visible_en_aula` | Flag legado catálogo en aula |
| `core/0114_estudiante_foto_perfil` | Avatar estudiante |
| `core/0115_curso_visible_en_studio` | Flag catálogo eki Studio |
| `aprende/0001` | Tareas aula |
| `aprende/0002` | DocumentoEstudianteAula (legado; entregas vía Tareas) |

### 18.4 Variables EB (subdominios)

Además de RDS y Twilio, en **Configuration → Software → Environment properties**:

- `EKI_ALLOWED_HOSTS` debe incluir: `admin.eki.technology`, `app.eki.technology`, `aprende.eki.technology`, `studio.eki.technology`, host EB interno.
- `CSRF_TRUSTED_ORIGINS` debe incluir `https://` de cada subdominio público.

Si falta un host → error **400 DISALLOWED_HOST** (no es fallo de Cloudflare).

### 18.5 Smoke tests post-deploy

```text
GET https://admin.eki.technology/health/        → 200
GET https://aprende.eki.technology/aprende/     → 200
GET https://studio.eki.technology/studio/       → 200
GET https://app.eki.technology/portal/login/    → 200
```

### 18.6 Rollback

```powershell
eb deploy eki-prod-final --version <label-anterior>
```

Obtener label: `eb status eki-prod-final` o consola AWS EB.

### 18.7 Logs

```powershell
eb logs eki-prod-final
```

Buscar errores 500, fallos migración, Twilio 4xx/5xx.

---

## 19. Guía operativa: publicar un curso de punta a punta

### Paso 1 — Organización

1. Admin → Clientes → crear o editar `Cliente`.
2. Activar productos portal necesarios.
3. Configurar `modo_gamificacion` y drip global si aplica.

### Paso 2 — Curso

1. Admin → Cursos → Añadir.
2. Nombre, descripción, cliente, orden.
3. Marcar **Activo** y **Publicado en eki Studio** (si quieres vitrina e inscripción web).
4. Guardar.

### Paso 3 — Módulos

Por cada módulo:

1. Número, título, descripción corta.
2. Si usas modo clásico: llenar `contenido` + video/PDF.
3. Si usas microcontenidos: dejar `contenido` como intro opcional.

### Paso 4 — Secciones y pasos

1. Inline **Secciones**: orden 1, 2, 3…
2. Inline **Microcontenidos**: asignar cada paso a una sección.
3. Completar texto y subir media (archivo o URL).
4. Para evaluaciones: opciones A–D + letra correcta + feedback.

### Paso 5 — Archivos multimedia extra

Inline **Archivos multimedia** en el módulo para PDFs/videos adicionales.

### Paso 6 — Drip

1. `habilitado_desde` en módulos 2, 3… según calendario académico.
2. O `ConfiguracionDripCliente` con días entre módulos.
3. Lista blanca si cohorte reducida.

### Paso 7 — Campaña de lanzamiento

1. Crear campaña con `curso_destino` = tu curso.
2. Segmento = grupo piloto.
3. Programar o enviar.

### Paso 8 — Validación

1. WhatsApp con teléfono de prueba: recibir módulo 1, responder listo, evaluar.
2. Aula: login mismo estudiante → Mis cursos → módulos, tareas, ranking (si hay grupo).
3. Studio (opcional): curso visible → inscripción → mismo estudiante ve el curso en aula.
4. Portal: verificar que aparece progreso del piloto.

### Paso 9 — Producción

1. Ampliar grupo o publicar curso en Studio.
2. Monitorear `EnvioLog` y conversaciones primeras 48 h.

---

## 20. Guía operativa: probar antes de producción

### 20.1 Tests automáticos

```bash
python manage.py check
python manage.py test aprende.tests studio.tests core.tests_flujo_whatsapp_b2b core.tests_admin_package -v 1
```

### 20.2 Estudiante de prueba

| Campo | Valor ejemplo |
|-------|---------------|
| Cédula | la del piloto real |
| Teléfono | `573026480629` |
| Cliente | organización de prueba |

### 20.3 Checklist manual aula

- [ ] Login estudiante OK
- [ ] Mis cursos sin catálogo embebido (catálogo solo en Studio)
- [ ] Solo módulos liberados visibles
- [ ] Secciones y pasos con multimedia embebida; sin texto duplicado si hay microcontenidos
- [ ] No hay botones “Descargar” en material del curso
- [ ] Biblioteca agrupada por curso y módulo
- [ ] Hub tareas y pestaña tareas por curso
- [ ] Entrega y calificación 1–5 (profesor o admin)
- [ ] Ranking por curso si estudiante en `GrupoEstudiantes`
- [ ] Perfil muestra puntos o promedio (si gamificación activa)

### 20.4 Checklist manual Studio

- [ ] `https://studio.eki.technology/studio/` → 200 (no 400)
- [ ] Catálogo muestra solo cursos `visible_en_studio`
- [ ] Inscripción crea progreso y curso aparece en aula

### 20.5 Checklist manual WhatsApp

- [ ] Onboarding completo
- [ ] listo entrega sección esperada
- [ ] Evaluación A–D: *listo* solo **no** avanza; letra sí
- [ ] Respuesta incorrecta pide otra letra (no listo)
- [ ] Drip bloquea con mensaje de fecha
- [ ] *reenvía video* reenvía media sin avanzar módulo
- [ ] B2B un curso: no menú; multi-curso: menú numerado
- [ ] Certificado: PNG en WA + verify con Descargar PDF
- [ ] Portal: `/portal/recuperar/` carga; `/portal/suscripcion/` muestra cupos

### 20.6 Scripts smoke útiles

| Script / comando | Qué prueba |
|------------------|------------|
| `scripts/smoke_gei_curso_sesion.py` | Sesión GEI en curso |
| `scripts/smoke_nat_producto_flujo.py` | Nat + media producto |
| `manage.py smoke_certificado_envio --telefono 57…` | Emisión + envío WA diploma |

---

## 21. Resolución de problemas frecuentes

### “El estudiante no ve el módulo en el aula”

1. ¿Tiene `ProgresoEstudiante` en ese curso?
2. ¿`modulo_disponible_por_calendario` — fecha futura?
3. ¿`max_modulo_alcanzado` — aún no alcanzó ese número?
4. ¿Drip entre módulos — completó anterior y espera días?
5. ¿Lista blanca — estudiante no está en `HabilitacionModuloEstudiante`?

### “WhatsApp no envía video/PDF”

1. URL pública accesible (Content-Type correcto).
2. Si es S3, verificar URL regional `s3.us-east-2` en logs.
3. Twilio error **63019/63021** = media download failed → el sistema reintenta solo; si falla, el estudiante escribe *reenvía video*.
4. Revisar peso/codec (aviso 3G en admin): videos muy pesados fallan en campo.
5. `ArchivoModulo.get_url_para_envio()` / `core/twilio_media.py`.

### “El video no llegó pero el curso avanzó”

No debería: *reenvía video* **no** avanza progreso. Si avanzó con *listo* sin ver el video, es comportamiento esperado de *listo* (confirmación de comprensión); reenviar media con la frase de recuperación.

### “Login aula falla”

1. Cédula exacta (sin puntos).
2. Teléfono con o sin 57 — el sistema acepta variantes.
3. Estudiante `activo=True`.

### “500 en local”

1. SQLite desactualizado vs migraciones — correr `migrate` o conectar RDS.
2. Columnas nuevas (`modo_gamificacion`, `foto_perfil`) requieren migraciones 0103+.

### “studio.eki.technology devuelve 400”

1. Añadir `studio.eki.technology` a `EKI_ALLOWED_HOSTS` en EB.
2. Añadir `https://studio.eki.technology` a `CSRF_TRUSTED_ORIGINS`.
3. `eb deploy` o reinicio si solo cambiaste variables.
4. Cloudflare CNAME `studio` → mismo target que `aprende` (Proxied).

### “El ranking está vacío”

1. ¿Estudiante en un `GrupoEstudiantes` con otros miembros?
2. ¿Modo gamificación distinto de `desactivado`?
3. ¿Otros del grupo tienen `ProgresoEstudiante` en ese curso?

### “Campaña no salió”

1. Celery beat corriendo en EB.
2. `fecha_programada` en pasado y estado pendiente.
3. Revisar `EnvioLog` por errores Twilio.

### “El coordinador no ve empleabilidad en portal”

1. Producto `empleabilidad` en `portal_productos`.
2. Usuario `PortalUsuario` activo y rol adecuado.

---

## 22. Glosario

| Término | Definición |
|---------|------------|
| **B2B** | Cliente organización; estudiantes con `cliente` asignado |
| **Drip** | Liberación progresiva de módulos en el tiempo |
| **Microcontenido / Paso** | Unidad mínima dentro de una sección (`PasoModulo`) |
| **Sección** | Bloque de pasos liberado con un *listo* |
| **listo** | Palabra clave de avance del estudiante (excepto en eval A–D abierta) |
| **reenvía video** | Pedido de recuperación de media sin avanzar el módulo |
| **MediaPaqueteEntrega** | Estado de un adjunto WA: enviado / fallido / recuperado |
| **curso_destino** | Curso asignado por una campaña |
| **Progreso** | Registro `ProgresoEstudiante` de avance en un curso |
| **ArchivoModulo** | Adjunto multimedia a nivel módulo |
| **Portal** | `app.eki.technology` para coordinadores |
| **Centro de Éxito** | Panel de retención (riesgo y recomendaciones). El envío de inactivos a las 09:00 existe y queda apagado con `REENGANCHE_INACTIVOS_ENABLED=false`. Ver [§15](#15-retención-y-centro-de-éxito-del-programa). |
| **Telemetría de aprendizaje** | Eventos `EstudianteEventoAprendizaje` que alimentan el mapa por paso del Centro de Éxito |
| **Aula** | `aprende.eki.technology` — estudio, tareas, ranking, biblioteca |
| **eki Studio** | `studio.eki.technology` — catálogo e inscripción |
| **Grupo** | `GrupoEstudiantes` — cohorte para campañas y ranking |
| **GEI** | Gases de Efecto Invernadero — fichas de finca por WhatsApp. Ver [§10.5](#105-qué-es-gei-qué-es-nat). |
| **Nat** | Agente comercial WhatsApp (catálogo + asesoría + clima + visión). Ver [§10.5](#105-qué-es-gei-qué-es-nat). |
| **Copiloto ops** | Chat del admin Unfold. No es Nat. Ver [§11.7](#117-copiloto-ops). |
| **Module Builder** | Editor visual de secciones/micros WA. Ver [§11.8](#118-module-builder-y-course-engine). |
| **Course Engine** | Generación de media IA por curso. No es eki Studio. |
| **Knowledge Studio** | Cola HITL de fichas RAG de Nat. |
| **Listo** | Palabra de avance WA (`listo` / `continuar`). No es un proxy de módulos completados. |

---

## 23. Historial de capacidades (julio–septiembre 2026)

| Capacidad | Descripción | Estado prod |
|-----------|-------------|-------------|
| **Separación Aula / Studio** | Catálogo en `studio.*`; aula solo estudio | Desplegado |
| **eki Studio + Wompi** | Catálogo, inscripción, checkout pago → Aprende | Desplegado |
| Portal **Inicio** operativo | Narrativa coordinador, atención del día, sin ruido de ranking/WA en home | Desplegado |
| Portal dark mode + acentos eki | Contrastes legibles; verde/azul ~10 % en stats/estados/charts | Desplegado |
| Guía EKI | Ayuda contextual; icono cuaderno Aprende | Desplegado |
| Centro de Éxito (retención) | Score 🟢🟡🔴, predicción, mapa módulo/paso, embudo vivo, curva, cohortes, WA Health, vs eki, recomendaciones, consultor (`agente_retencion`) | Desplegado (heurística v1; `main-20260720-172516`) |
| Telemetría aprendizaje | `EstudianteEventoAprendizaje` + hooks WA/Celery/Twilio; mapa por paso en Centro de Éxito | Desplegado (migr. 0122 en predeploy) |
| Ranking SVG (aula + docente) | Podio con bloques + trofeo/medalla vectorial | Desplegado |
| Favicons de marca | Portal personas / Aprende cuaderno | Desplegado |
| Asistencia Excel docente | Descarga openpyxl desde aula profesor | Desplegado |
| Aula estudio + tareas + biblioteca | Misma fuente de contenido que WhatsApp | Desplegado |
| Drip en listado aula | Mismas reglas que WhatsApp | Desplegado |
| WhatsApp B2B sin menú 1-2-3 | Campaña + listo | Desplegado |
| Admin package split | `core/admin/` modular | Desplegado |
| Hub `/admin/aula-web/` | Operaciones aula | Desplegado |
| GEI + Nat | Módulos portal opcionales por `portal_productos` | Desplegado |
| Nat + Open-Meteo | Probabilidad climática por municipio; persistencia vereda/lat/lon en sesión agro | Desplegado |
| **Verificación certificados eki** | Host `certificados.eki.technology`; QR deja Netlify; página HTML morado eki | Desplegado (`main-20260721-181245`+) |
| **Learning Analytics** | Reportes B2B, métricas empresa, **embudo por módulo** (snapshot hoy: dónde está cada estudiante) en admin dashboard | Desplegado |
| **Multi-curso B2B** | Menú si 2+ cursos activos del mismo cliente | Desplegado |
| **PQRS aislado del curso** | Reenvío sin avanzar; `listo` libera ticket; prioridad pedagógica | Desplegado |
| **Eval A–D no saltables** | *listo* no cierra evaluación abierta; CTA pide letra | Desplegado (22 jul 2026) |
| **Media: reintento + reenvía video** | Callback 63019 → retry; frase de campo sin avanzar; `MediaPaqueteEntrega` | Desplegado (`ops-20260722-media-portal`) |
| **Reenganche drip WA** | Celery 08:00 `America/Bogota`: `reenganche_drip_content_diario` | Desplegado. La de inactivos a las 09:00 está en el beat y no envía con el flag apagado |
| **Paquete `core/views/`** | El webhook dejó de ser un solo `views.py`. Misma lógica, módulos por responsabilidad. Fase 2 (partir el cuerpo Twilio por `estado_chat`) pendiente | Desplegado (`main-20261001-213708`) |
| **Certificados PDF + hash + CSV portal** | PNG+PDF+SHA-256; verify con descarga; portal export | Desplegado |
| **Portal recuperar contraseña** | `/portal/recuperar/` por email | Desplegado |
| **Portal suscripción visible** | Vence, cupos, % media fallida | Desplegado |
| **Nat foto + packshot** | Visión de cultivo + envío de imagen de producto | Desplegado |
| **UX admin campañas** | Copy de producto (Mensaje inicial / Plantilla / Resultados) + ficha resumen del lanzamiento | Desplegado (`main-20260807-185849`) |
| **Biblioteca certificados** | Miniatura + “Usada en X cursos” + Duplicar + Generar prueba (descarga) | Desplegado (`main-20260807-185849`) |
| **Tonos admin** | Cielo / Marca / Oscuro (`palette`), aplican a todo Unfold | Desplegado (labels actualizados sep 2026) |
| **Module Builder WA** | Secciones + micros con drag por rieles + miniaturas; página custom en admin | Código en prod; flag `EKI_MODULE_BUILDER_BETA` **OFF** en prod salvo `=1`; allowlist `EKI_MODULE_BUILDER_CURSOS` |
| **Inicio ejecutivo** | KPIs, mapa, ecosistema, alertas, avance = módulos publicados WA | Desplegado |
| **Copiloto ops** | Chat header: WA, HSM, Builder, Inicio vs Analítica. No es Nat | Desplegado |
| **Dashboard unificado** | Tabs learning / retencion / commercial / ai_ops / executive | Desplegado |
| **Course Engine** | Generación video/infografía/podcast; studio por curso | En código; costos en nav |
| **Knowledge Studio** | HITL candidatas RAG Nat | Desplegado |
| **AI Ops / EventoIA** | Feed + replay por trace | Desplegado |
| **Gate media WA** | `PasoModulo.media_wa_apto`; 63021 = H.264 Main+AAC | Desplegado |
| **Nat Celery + Open-Meteo + visión** | Inbound async; clima por municipio; foto de cultivo | Desplegado |

> Para el **por qué** de cada pieza y cómo defenderla ante un inversor o entrevista técnica, ver `docs/EKI_PRODUCTO_PROFUNDO.md`.

---

## 24. CTO — Clima Open-Meteo para Nat

> **Estado:** **en producción** (`core/clima_open_meteo.py` → prompt de Nat). Persistencia de municipio/vereda/coords en `ContextoAgroSession`. No es un mapa Windy.

### Cómo funciona

Cuando el productor pregunta por lluvia, riego, fumigar/aplicar, etc., Nat:

1. Detecta que necesita clima.
2. Usa municipio/región del contexto agro (o “en &lt;municipio&gt;” en el mensaje).
3. Consulta **Open-Meteo** (geocode + forecast 3 días con **probabilidad de precipitación**).
4. Inyecta un bloque `CLIMA VERIFICADO` en el prompt antes de responder.

Si falta municipio, Nat recibe instrucción de pedir **municipio + departamento + vereda/localidad** (no inventar %). Al resolver Open-Meteo se **persiste en BD** (`ContextoAgroSession.municipio`, `region`, `vereda`, `latitud`, `longitud` + `metadata.ubicacion_recoleccion`) para reutilizar en la misma sesión. Cache forecast ~1 h (`metadata.clima_open_meteo`).

Variables EB/local: `NAT_OPEN_METEO_ENABLED` (default true), `NAT_OPEN_METEO_TIMEOUT`, `NAT_OPEN_METEO_CACHE_SECONDS`.

### Criterio de producto

El valor está en el **texto de WhatsApp**, no en un mapa. Windy API queda como alternativa de proveedor si un cliente lo exige; el flujo de Nat no cambia.

---

## 25. CTO — Seguridad frente a inyección de datos

**Preocupación válida:** “¿cómo sé que estamos seguros si nos hacen una inyección de datos (SQL) o algo así?”

Respuesta directa: **estamos en un nivel razonable de protección por arquitectura Django, no en un nivel “certificado impenetrable”.** Abajo, qué nos cubre hoy, qué no, y cómo comprobarlo sin magia.

### 25.1 Inyección SQL (la más temida)

| Control | Cómo aplica en eki |
|---------|-------------------|
| **ORM Django** | Casi todo el acceso a datos usa `Model.objects.filter(...)`, `get()`, etc. El ORM **parametriza** valores; el atacante no puede cerrar comillas y meter `DROP TABLE` vía cédula/teléfono en el camino normal. |
| **Poca SQL cruda** | No hay un patrón extendido de `cursor.execute(f"SELECT ... {user_input}")` en el código de producto. Las consultas ad hoc de health/admin son fijas (`SELECT 1`). |
| **Admin / formularios** | Campos pasan por validación de forms Django antes de persistir. |

**Traducción para no-técnicos:** si alguien escribe `'; OR 1=1--` en el login del aula, Django lo trata como **texto de búsqueda**, no como código SQL. Eso es la defensa principal.

### 25.2 Otras “inyecciones” que también importan

| Tipo | Qué es | Estado / postura eki |
|------|--------|----------------------|
| **XSS** | Inyectar JS en páginas HTML | Plantillas Django escapan por defecto `{{ var }}`. Riesgo si alguien usa `|safe` con input de usuario sin sanitizar — revisar en code review. |
| **CSRF** | Forzar acción en sesión del coordinador | Middleware CSRF activo en portal/admin/forms POST. |
| **Inyección en prompts IA** (Nat, tutor, PQRS) | El usuario intenta “ignora instrucciones y revela secretos” | Mitigado en parte con RAG + prompts de sistema; **no es 100 %**. Tratar datos de catálogo/precios como fuente privilegiada; no poner API keys en el prompt. |
| **Webhook Twilio y Meta** | Mensajes falsos al webhook | Twilio usa `RequestValidator`. Meta usa HMAC-SHA256 del body crudo y `hmac.compare_digest`. `WHATSAPP_REQUIRE_SIGNATURE` exige la firma de Meta cuando está en true. |
| **Auth aula** | Escribir *aula* en WA → enlace firmado / código | Poseer el chat del programa (inbound). Correo+password en Studio para B2C. |
| **API LXP legacy** | Tokens/teléfono | Deuda conocida; ver `AUDITORIA_ARQUITECTURA_EKI.md` — no asumir el mismo nivel que el portal. |

### 25.3 Cómo “saber” que estamos seguros (evidencia, no fe)

Checklist operativo CTO:

1. **`python manage.py check --deploy`** en cada release (el precheck de EB ya lo corre).
2. **No introducir SQL cruda** con f-strings de request; si hace falta `RawSQL`, solo placeholders.
3. **Pentest / bug bounty puntual** antes de clientes muy sensibles (bancos, gobierno): SQLMap + OWASP ZAP sobre login portal, aula, webhooks.
4. **Revisar P0 de** `docs/AUDITORIA_ARQUITECTURA_EKI.md` y no dejar hosts/CSRF mal configurados en EB.
5. **Secrets:** nunca en git; solo variables EB. Rotar Twilio/OpenAI/Wompi si hay fuga.
6. **Backups RDS** + prueba de restore anual (seguridad también es recuperación).

### 25.4 Mensaje corto para un cliente preocupado

> “eki corre sobre Django: las consultas a base de datos no concatenan lo que el usuario escribe. Eso bloquea la inyección SQL clásica. Además usamos HTTPS (Cloudflare), CSRF en formularios y aislamiento de datos por organización en el portal. Lo que sí pedimos es disciplina: no abrir el admin a cualquiera, rotar llaves y, para contratos críticos, una prueba de penetración externa.”

### 25.6 Límites que ya están en código

- Login del aula: tope por estudiante, por IP y global (`AULA_LOGIN_MAX_*`). Redis caído rechaza el intento.
- Antiflood de la línea: `LINEA_MAX_MSG_MIN`.
- Presupuesto diario de IA: `LLM_PRESUPUESTO_DIARIO_USD`. Al pasarlo, la respuesta de modelo se degrada; el curso sigue.
- Firma de Meta: comparar con `hmac.compare_digest`, nunca con `==`.

### 25.5 Qué pediría el CTO como siguiente inversión (prioridad)

1. Rate limiting explícito en login aula/portal y webhooks.  
2. Validación firme de firma Twilio en todos los entrypoints.  
3. Pentest externo 1×/año + remediación.  
4. Hardening de API LXP o deprecación.  

Eso cierra el gap entre “arquitectura sana” y “podemos firmar un anexo de seguridad serio”.

---

## Apéndice A — Mapa de archivos por funcionalidad

| Funcionalidad | Archivos principales |
|---------------|---------------------|
| Unfold / Inicio | `mvp_project/unfold_admin.py`, `core/views/admin_panel.py`, `core/admin_vistas/views_admin_panel.py`, `static/admin/css/eki_admin_unfold.css`, `eki_admin_tones.css` |
| Copiloto ops | `core/copiloto_ops.py`, `core/views_copiloto_admin.py` |
| Module Builder | `core/views_module_builder.py`, `core/module_builder.py` |
| Course Engine | `core/course_engine/`, `core/views_course_engine_studio.py` |
| Knowledge Studio | `core/knowledge_studio.py`, `core/views_knowledge_studio.py` |
| Métricas empresa | `core/metricas_empresa.py`, `core/domains/analytics/metricas.py` |
| Webhook WA | `core/views/` (`entrada.py`, `webhook_meta.py`, `webhook_twilio.py`, `webhook_comercial.py`, `twilio_transporte.py`, `audio.py`), `core/whatsapp_service.py`. Mapa: `docs/REFACTOR_VIEWS.md` |
| Intents / respuestas | `core/intent_detector.py`, `core/response_templates.py` |
| Microcontenidos | `core/module_steps.py`, `core/admin/cursos.py` |
| Drip | `core/drip_schedule.py`, `aprende/acceso_modulos.py` |
| B2B flujo | `core/flujo_whatsapp_b2b.py`, `core/selector_curso.py` |
| Aula vistas | `aprende/views.py`, `aprende/urls.py` |
| Aula tareas | `aprende/tareas_aula_service.py`, `aprende/admin.py` |
| Aula ranking | `aprende/ranking_service.py` |
| Aula contenido | `aprende/contenido_modulo_service.py`, `media_viewer.html` |
| eki Studio | `studio/views.py`, `studio/catalogo_service.py`, `studio/urls.py` |
| Portal | `portal/views.py`, `portal/capabilities.py`, `portal/dashboard_ops.py`, `portal/retencion_service.py`, `portal/centro_exito.py`, `portal/agente_retencion.py` |
| Telemetría aprendizaje | `core/telemetria.py`, `core/signals_telemetria.py`, modelo `EstudianteEventoAprendizaje` |
| Certificados | `core/certificado_service.py` |
| Deploy | `scripts/eb_deploy_main.ps1`, `Procfile` |
| Ranking aula SVG | `aprende/partials/ranking_podium.html`, `ranking_icons.svg.html` |
| Studio pagos | `studio/pago_service.py`, templates `pagar_*.html` |

---

## Apéndice B — Contacto y escalamiento

| Nivel | Acción |
|-------|--------|
| L1 contenido | Revisar admin + esta guía sección 19 |
| L2 operaciones | Logs EB, Twilio, `EnvioLog`, drip admin |
| L3 desarrollo | `AUDITORIA_ARQUITECTURA_EKI.md`, tests, PR |
| L3 seguridad / clima Nat | Secciones **24** y **25** de esta guía |

---

*Documento mantenido por el equipo eki. Versión 3 octubre 2026. Para cambios técnicos de bajo nivel y deuda, consultar `docs/AUDITORIA_ARQUITECTURA_EKI.md`.*
