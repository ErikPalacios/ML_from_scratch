---
name: project-public-launch
description: "Plan to publish the 5 apps publicly (reach first, income optional), user in Mexico; plan doc location and key decisions"
metadata:
  node_type: memory
  type: project
  originSessionId: 3de0f18f-53ae-4c2e-a004-d1f57ba7a0ac
  modified: 2026-11-02T21:42:31.704Z
---

Meta (2026-11-02): lanzar al público las cinco apps (Ronda de Diseño ML, cheat sheets, laboratorio Transformer, Atlas, Tablero). Prioridad: **alcance y portafolio**; ingresos solo si es posible, aunque sean pocos. El usuario está en **México** (Stripe México, contador, aviso de privacidad LFPDPPP).

Plan completo en `docs/plan-lanzamiento.md` (rama `claude/app-monetization-docker-practice-ac7dba`). Fases 0–8: preparación/auditoría, publicar las cuatro estáticas, portada+SEO, demo del tablero, beta y lanzamiento, cuentas/sync, Docker kata local + terminal simulada, donaciones/cobros, sandbox remoto.

**Pasada de probadores simulados hecha (2026-11-02):** 6 agentes de solo lectura; correcciones desplegadas y en PR #2 (rama claude/beta-fixes, sin fusionar); pendientes en docs/lanzamiento/pasada-probadores-simulados.md. El laboratorio ahora tiene service worker (`node build.mjs --web`). Al desplegar proyectos de Vercel, correr los `cd` en subshells y nunca en paralelo. El usuario preguntó si puede pasar la app «por design» para mejorar el diseño: se le pidió aclarar cuál herramienta (Claude Design, Figma, Adobe Express) y qué mejorar; recomendé empezar por la portada, después de la beta. **PR #1 fusionado a main (2026-11-02, merge commit 089a469).** Lección: `vercel link` en un repo Git conecta el proyecto nuevo al repo; al fusionar, Vercel desplegó desde la raíz y dejó mal la demo (404) — se restauró con `npm run deploy` y se hizo `vercel git disconnect` en tablero-demo, portada y atlas-arquitecturas. Solo `laboratorio-transformer` sigue conectado a Git (se despliega solo al empujar a main). Al crear un proyecto Vercel nuevo con `vercel link`, desconectar Git de inmediato. **Fase 4 preparada (2026-11-02):** README es/en, plantillas de issues, docs/lanzamiento (beta-guia, publicaciones), apps/portada/tools/qa.mjs (revisa los 6 sitios; último resultado: todo bien). NADA publicado ni enviado: invitar probadores, activar Web Analytics y publicar son del usuario. Las plantillas de issues y el README solo se ven en GitHub cuando el PR #1 se fusione a main. **Fase 3 hecha (2026-11-02):** demo del tablero en https://tablero-ml-demo.vercel.app (apps/tablero-demo, backend en el navegador, proyecto ficticio, editable y privado por visitante; el seed real de Caso1 se reemplaza por un stub en el build). `tablero-ml` de producción NO se redesplegó con el refactor de app.js. **Estado (2026-11-02):** Fases 0, 1 y 2 hechas; PR https://github.com/ErikPalacios/ML_from_scratch/pull/1 abierto (no fusionado). En producción: ml-desde-cero (portada, nombre de trabajo), ronda-diseno-ml, cheat-sheets-ml, atlas-arquitecturas, laboratorio-transformer (`*.vercel.app`). El repo de GitHub ya era público. Siguiente: Fase 3 (demo del tablero) o 4 (beta/lanzamiento); falta dominio, activar Web Analytics, decidir historial del repo. Al desplegar: el laboratorio se despliega desde la raíz del repo (Root Directory del proyecto); no correr comandos `cd` en paralelo (se cruzaron proyectos una vez).

**Why:** el usuario quiere experiencia real lanzando una app con gente conectada, y una pieza de portafolio de infraestructura (laboratorio Docker dentro de las cheat sheets).

**How to apply:**
- Atlas vive solo en su rama (no en `main`); integrarlo en Fase 0.
- Tablero es de un solo usuario y trae datos de Caso1: nunca publicarlo tal cual; demo de solo lectura con ejemplo.
- Auditar repo e historial antes de hacerlo público.
- Vercel Hobby es solo no comercial: al cobrar, pasar a Pro.
- Cada fase debe caber en una ventana de 5 h ([[feedback-phase-size-usage-limit]]).
- Relacionado: [[project-cheat-sheets]], [[project-tablero-ml]], [[project-atlas-arquitecturas]].
