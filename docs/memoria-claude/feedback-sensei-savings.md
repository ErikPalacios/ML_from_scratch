---
name: feedback-sensei-savings
description: "Sensei token savings are allowed only on mechanical work; the deep review (facts, clarity, assumed knowledge) and hand-made figures are never cut"
metadata:
  node_type: memory
  type: feedback
  originSessionId: f8d4abf1-3d14-476d-ade0-952ab21c3e4e
  modified: 2026-11-05T19:40:08.792Z
---

On 2026-11-05 the user approved a token-saving process for Sensei phases from phase 4 on. It is written in docs/plan-sensei.md §4:
- one new session per phase;
- window-sized batches (≈ 5 lessons), with a word budget per section from the start;
- per-lesson Ronda data packs, extracted cheaply at the start of the phase;
- a cheaper model at low effort only for mechanical checks: running the recompute scripts, comparing code with its salida, and checking the screenshots.

**Why:** phase 3 cost ≈ 1.75 % of the weekly limit per lesson. The user asked how to burn the weekly limit slower and still get the same result. They set two conditions:
- «siempre priorizando … revisión de fondo de hechos, claridad y conocimiento supuesto»;
- the figures keep being made by hand «para que sigan quedando geniales».

**How to apply:**
- Never trade review depth or figure quality for tokens.
- The large model writes and does the deep review: a facts pass, then a clarity and assumed-knowledge pass.
- If a window runs short, move a lesson to the next window instead of dropping a review.
- Measure the weekly % per lesson after each phase.

Related: [[project-sensei]], [[feedback-sensei-depth]], [[feedback-phase-size-usage-limit]].
