---
name: feedback-workflow-authorization
description: Standing authorization (2026-09-29) to use multi-agent Workflow orchestration for Ronda de Diseño ML phases without asking each time
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1f5dd9f4-b544-45af-9c8b-b92ae2aea7a5
  modified: 2026-09-29T17:33:34.925Z
---

The user gave standing authorization (2026-09-29): "te doy autorización de activarlo cuando lo necesites" — use multi-agent workflows (the Workflow tool / ultracode-style orchestration) whenever a phase of the Ronda de Diseño ML app needs it, without asking for explicit opt-in each time. A plain "Fase N" request is enough to run the full recipe.

**Why:** the per-phase recipe (parallel build agents + content review + verify-then-apply fixers) is what keeps quality; reviews found 38–81 real issues per phase. The user doesn't want to repeat "con workflow" every time.

**How to apply:** for each requested phase, run the sized recipe from [[feedback-phase-size-usage-limit]] (not maximal fan-out — respect the 5-hour usage window; keep effort "high"). The user cannot have Claude flip the ultracode setting itself; this authorization replaces that need for this project only. The user can revoke it at any time.

Related: [[project-ronda-diseno-ml]]
