---
name: project-tablero-ml
description: "Tablero de proyectos ML (apps/tablero-ml): metro-map project tracker per course pattern, Upstash Redis + one Vercel Function, offline copy, Claude Code token API; C01 preloaded from Caso1"
metadata:
  node_type: memory
  type: project
  originSessionId: cead5867-0c49-4810-a318-5ede35da7908
  modified: 2026-10-26T18:05:53.086Z
---

Started 2026-10-26 at the user's request: a dashboard to track each ML project they build and resume fast after days away. It lives in apps/tablero-ml, built on branch claude/ml-projects-dashboard-ec665e.

- **Stack:** vanilla JS (no framework, no npm deps), styled like the cheat sheets. One Vercel Function, `api/index.mjs`; vercel.json rewrites `/api/:path*` to `/api/index?__route=:path*`. The logic is in server/handler.mjs.
- **Data:** each project is one JSON doc in Upstash Redis via REST fetch, with a Lua compare-and-set. Upstash was chosen over Neon because it is simpler for one user.
- **Edits:** every change is a path op (`set`/`insert`/`remove`/`move` with `#id` segments). Shared code is in web/js/shared/ (model, ops, summary, factory, seed-c01, generated templates).
- **Offline:** a localStorage copy plus an op queue (sync.js). sw.js caches the app shell only.
- **Auth:** APP_PASSWORD; an HMAC cookie `__Host-tablero` signed with SESSION_SECRET; API_TOKEN as a restricted Bearer token for Claude Code. The `/api/claude/<id>` endpoints take Spanish keys (paso, bitacora, retomar, decision).
- **Templates:** `npm run templates` (tools/gen-templates.mjs). Sources:
  - the recorrido sheet's content-w1..w4;
  - course section titles, vm-loaded from ml-system-design;
  - fuentes/patterns-done.json (batch, llm, streaming, edge criteria) and patterns-extra.json (asincrono = C04, hibrido = C07). Agents wrote both from the course in phase 1.
- **C01 seed:** web/js/shared/seed-c01.mjs, Caso1's real state as of 2026-10-26. Hito 1 is in progress and the next step is 1.4. Untracked files: app/*.py and scripts/predict_once.py.
- **Checks:** `npm test` (21 tests) and `npm run check`. The check covers Chrome at 375/768/1024 in light and dark, plus an offline queue test that uses tools/local-server.mjs `/__offline`.
- **Deploy:** Vercel project `tablero-ml` (team erikpalacios-projects), production URL https://tablero-ml-hazel.vercel.app. First deployed 2026-10-26 with BUILD cba90adaf3eb. Production mode deployed the same day with BUILD 3d922e519c7f (main at 33999b6).
  - The prod C01 stays stored as v1 in Redis and is migrated on every read; the first write persists v2.
  - Prod also has a user-made test project «tbrbtbrbttbxfg»; leave it alone.
  - The project is linked from the main checkout's apps/tablero-ml.
  - `vercel link` auto-connected the GitHub repo; I ran `vercel git disconnect`. It also edited .gitignore; I reverted that.
  - Env vars: KV_REST_API_URL/TOKEN (Upstash Free, us-east-1), plus APP_PASSWORD, SESSION_SECRET and API_TOKEN (Production, sensitive). A copy of the token is in ~/.tablero-token (mode 600) for Caso1's .env.
  - README has the CLAUDE.md text for Caso1.
- **Phase 2, production mode (2026-10-26, at the user's request: «más serio de producción y menos didáctico… que me exija cálculos fundamentales previos en cada paso»):**
  - English UI, schema v2 and migrate.mjs (migration on read).
  - A `kickoff` step («Requirements & Capacity Plan») in every pattern.
  - An entry gate per step with 317 calcs and 418 inputs (fuentes/calcs-*.json, written by agents from the course and re-checked by the engine in gen-templates).
  - The user types the answer and the board verifies it; Formula toggle; Reveal (eye) counts toward the gate but is recorded.
  - Hard gate: blocks in_progress/done unless the gate is met or a waiver with a reason is filed. The token can only answer calcs and set vars; no reveal or waiver.
  - The user chose English, «yo calculo y la app verifica + ojo», and «bloquea con waiver».
  - C01 seed v2: only DESIGN.md's actual calcs answered, log_bytes = 400 (the DESIGN assumption). seed-c01-v1.mjs and legacy-es.mjs exist only for the migration.
  - CLAUDE.md v2 text: docs/claude-md-caso1.md (Spanish v1 keys still work).
- **Roadmap (README):** phase 3 = review the content of the 6 non-C01 patterns against the course, plus search; 4 = charts and timelines; 5 = CLI.

**Why:** the user works on the C01 in Caso1 in two rounds (guided, then solo) and wants one source of state shared by their phone, tablet and Mac, and by Claude Code sessions.

**How to apply:** don't touch Caso1 (read-only). Deploy only when asked, from the main checkout's apps/tablero-ml. Verify the deploy by matching the `BUILD` in prod `/sw.js` with the one in local `dist/sw.js`.

Related: [[project-cheat-sheets]], [[project-ronda-diseno-ml]], [[feedback-phase-size-usage-limit]]
