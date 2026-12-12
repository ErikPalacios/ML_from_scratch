---
name: project-usage-limits-fable
description: "Max plan limits (5h, weekly all models incl. Fable, weekly Fable) plus manual resets (1 total, 2 Fable); plans must squeeze the total weekly pool"
metadata:
  node_type: memory
  type: project
  originSessionId: daf496a5-1ff5-4ce9-8c15-d9291f3225e3
  modified: 2026-11-13T02:45:36.274Z
---

As of 2026-11-12 the Max plan shows: 5-hour window, weekly all models, weekly Fable 5.2. Fable usage ALSO counts toward the all-models weekly (user confirmed), so the total weekly pool is the real bottleneck. Both weekly pools reset Wednesday 21:00 Mexico time. The user holds manual resets: 1 for the total weekly, 2 for the Fable pool only. The user wants every app plan to optimize tokens around these.

**Why:** unused budget is lost at reset; writers are the biggest cost (16 of 21 points in Sensei phase 7, see [[project-sensei]]).

**How to apply:** strategy in docs/plan-ia-privada.md section 8 (branch claude/dojo-ml-engineer-stations-f54079). Pick models by quality per point of the total; calibrate Fable vs Opus writers in the first lesson phase; save only on mechanical work (see [[feedback-sensei-savings]]). Never use or trigger any reset without the user's explicit OK (user insisted 2026-11-13); only recommend: the total reset only when it's above 90 % with 3+ days left (sprint week); use Fable resets only if Fable caps out while the total still has 20–30 %. Unconfirmed: whether resets expire, and whether the total reset also clears Fable. Check get_usage before launching a phase. Fits [[feedback-phase-size-usage-limit]].


**Calibration result (2026-11-13, Sensei phase 8):** a Fable writer cost ≈ 3.4× an Opus writer of the total limit for the same lesson at the same effort (12 vs ≈ 3.5 points of the 5-hour window; ≈ 1 vs ≈ 0.5 weekly), with a worse draft (27 vs 18.75 fact corrections). Writers → Opus medium; reviews → Opus high. One lesson raised the Fable bar 4 %, so Fable never caps first and its resets are not needed.
