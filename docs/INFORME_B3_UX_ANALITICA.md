# Informe B3 — UX analítica portal

**Corte:** B3 del plan estabilización § Admin + analítica  
**Fecha:** 3 de diciembre de 2026  
**Rama:** `slice/admin-b3-ux-analitica` @ `origin/main` (~`3d731d3b`)  
**Worktree:** `eki_wt/slice_b3`  
**Precedente:** `docs/INFORME_B1_GLOSARIO_METRICAS.md`, `docs/INFORME_B0_ANALITICA_INVENTARIO.md`

**Gate B3:** una idea por sección; first fold con menos competidores visuales; copy alineado B1; sin rediseño de marca ni cards decorativas nuevas. **Sin** cambio de fórmulas (B2) ni tenancy (B4).

---

## 1. Inventario breve — ruido antes

| Superficie | Problema UX |
|------------|-------------|
| **Analítica › Uso** | Una sola grilla de ~17 cajas 3×N: mismo peso visual para resumen, retención, NPS con bandas y destacados. |
| **NPS en Uso** | Bandas promotor/pasivo/detector duplicaban la página `/portal/analitica/nps/`. |
| **Gráficos** | Tres barras seguidas sin encabezado de sección; fácil confundir con KPI strip. |
| **Habilidades / IA** | Varios `h2` seguidos (IA, comparación, por persona) sin jerarquía. |
| **Impacto** | Solo párrafo largo; sin título de sección. |
| **Inicio (hero)** | Línea densa «En curso / Finalizados» sin puente a Analítica ni aviso B1 (≥1 módulo vs avance real). |
| **Métricas por curso** | Nota al pie de 5 líneas compitiendo con la tabla. |

---

## 2. Distill — después

| Superficie | Cambio |
|------------|--------|
| **Uso** | Tip glosario B1 → **Resumen** (6 KPI) → Conversión → Actividad → Destacados → **Tendencia mensual** (gráficos). |
| **NPS** | Solo número + enlace en resumen; bandas solo en `analitica_nps.html`. |
| **NPS página** | Una frase de definición en cabecera; panel de bandas sin repetir fórmula larga. |
| **Cursos / inscritos** | Subtítulo y nota en 2–3 líneas con términos B1 (inscritos, inicio real). |
| **Inicio** | Una línea de avance + enlace «Analítica › Uso». |
| **Habilidades** | Un `h2` + leads; IA bajo `h3` Asesores / Por persona. |
| **Impacto** | `h2` + lead corto; indicadores sin captura muestran «Sin dato publicado aún» (definición interna, no subtítulo gris en HTML). |

Patrones: jerarquía tipo Carbon (presentación arriba, exploración abajo); cajas `ana-box` / `panel` existentes; sin purple glow ni cards nuevas.

---

## 3. Antes / después (copy clave)

| Antes | Después |
|-------|---------|
| Subtítulo «Uso de plataforma de …» | «Resumen de uso … una idea por bloque» |
| Grilla única 17 cajas | 6 en **Resumen** + grupos con `h2` |
| NPS + 3 mini-cards en Uso | NPS en resumen; bandas en NPS |
| Gráficos sueltos | Bajo **Tendencia mensual** + lead «no North Star 7d» |
| Hero: tooltip solo en `title` | Texto + enlace explícito a Uso (avance real) |
| Nota mc-nota 5 líneas | 3 líneas + **Inscritos** / inicio real |

---

## 4. Checklist UX (gate B3)

- [x] First fold ≤6 cajas de misma jerarquía (Resumen).
- [x] Cada bloque: un `h2` + una frase (`ana-section__lead`).
- [x] Tip/glosario enlaza nombres B1 (registrados, en curso, inscritos, activos este mes).
- [x] NPS sin duplicar bandas en Uso.
- [x] Sin nuevos componentes decorativos; CSS local en plantillas (tokens `--borde`, `--surface`).
- [x] Tests HTML portal actualizados (`tests_metricas_curso`, contrato etiquetas B1).
- [ ] QA browser opcional post-merge (skill `eki-browser-qa`).

---

## 5. Qué no tocar (ownership)

- Fórmulas Python (`uso_plataforma`, `metricas_curso`, `nps_cierre`) — B2.
- Admin Medir / ops_contrato — fuera de B3.
- Tenancy portal — B4.

---

## 6. Criterio de listo

1. Coordinador abre Analítica › Uso y lee resumen sin scroll infinito de cajas equivalentes.
2. NPS y series mensuales tienen pantalla o sección propia clara.
3. Inicio no contradice Analítica sin el aviso ≥1 módulo vs avance real.

**Pasa a:** PM (cierre slice) · QA (smoke portal) · B4 si aplica.