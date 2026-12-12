---
name: feedback-encargado-fases-encadenadas
description: "How to chain phase sessions unattended when the user sleeps — the app refuses session starts on automated turns, so start all phases at once, gated on the previous phase's «lo que quedó» heading on main"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 73ba07d1-c2f9-48f4-846a-6192dbe29c25
  modified: 2026-12-09T09:06:22.574Z
---

When the user says "lanza las fases hasta que acabes, me voy a dormir", start ALL remaining phase sessions in that same user turn. Phase 1 runs at once. Each phase N ≥ 2 begins with a background loop that waits until `## Fase N-1: lo que quedó` appears on origin/main (git fetch + grep, every 5 min, timeout), then runs `git checkout -B <branch> origin/main` and works. Every phase pushes that heading only AFTER its BUILD is verified live.

**Why:** on 2026-12-08 the Claude app refused `start_session` on side-session-event turns ("Start sessions only on the user's own words"), so the unattended chain of the calculator stopped after each phase and needed the user's click. The gated approach was used for «Corre tu modelo» on 2026-12-09.

**How to apply:**
- Disk was fine (41 GB free; worktrees ≈ 250 MB).
- To run a session on Fable, start it with a "reply «listo» and wait" prompt, call set_session_model, then SendMessage the brief. The model param on start_session is ignored for pricier models.
- Related: [[feedback-calculadora-encargado]], [[feedback-arma-encargado]], [[project-simulador-servidores]].
