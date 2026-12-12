---
name: feedback-dojo-station-shorthand
description: «Vamos con la estación N» (in a fresh session) = build the whole Dojo station N end to end and publish it via main; no further brief needed
metadata:
  node_type: memory
  type: feedback
  originSessionId: 4d9f188d-ac63-41e2-aa22-e9bb5ff3b0d3
  modified: 2026-11-17T23:03:16.797Z
---

The user (2026-11-17) will open one fresh session per Dojo station and just write «Vamos con la estación N» (or «la estación N del Dojo»). That is the full brief. It means, for C01 trunk station N in `apps/taller-ai` (or a branch station if they name the branch):

1. Read §12 of `docs/plan-taller-ai.md`, the README («Agregar una estación», «Tu tablero») and the existing stations (1, 2, 3, 7) as models; the station's line in `content/tronco.json`, its section of the «Del dato a producción» cheat sheet and its Sensei lesson.
2. Content JSON valid against `tools/schema.mjs`: concepts (defined from zero, with analogy), precálculos at both scales, Guiado with REAL outputs only, Solo objectives, fault catalog, repaso, the 4 prompts and the kit's `CLAUDE.md`. Rounds always named in full (Construir con ayuda / Construir solo / Romper con ayuda / Romper solo).
3. Kit + `-solucion/` with `probar.sh` / `probar-fallas.sh`; `taller/registro.py` + `taller/progreso.json` copied from another kit with its `ESTACION`. Runs on the M4 MacBook Air, no GPU/cloud, cost zero, ports not colliding with other stations. Every fault: check detects it, documented fix passes `romper.py --verificar`, `--restaurar` leaves all green.
4. Fact review against official docs. `node apps/trueml/sync.mjs` so the portada/Sensei pick it up. `npm run check` passes.
5. Commit, merge to `main`, `git push origin main`, wait for Vercel, verify live files vs `dist/` (BUILD of `/sw.js`, kit sha). Update §12. Must fit one 5-hour window.

**Why:** the user prefers one fresh session per station over nested sessions (cheaper than routing notes through a long parent session) and doesn't want to retype the brief each time.

**How to apply:** don't ask for scope; start working. Do stations one at a time (shared files: §12, portada/Sensei data). Docker on this Mac: use a temp `DOCKER_CONFIG` without `credsStore` (see [[project-taller-ai]]). Related: [[feedback-deploy-each-phase]], [[feedback-explain-from-zero]], [[feedback-no-invented-codes]], [[feedback-phase-size-usage-limit]].
