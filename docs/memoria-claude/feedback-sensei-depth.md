---
name: feedback-sensei-depth
description: "Sensei must teach ML engineering for real (main goal); reading the Ronda is a consequence. Lessons need Ronda-level depth, calculators and exercises"
metadata:
  node_type: memory
  type: feedback
  originSessionId: f8d4abf1-3d14-476d-ade0-952ab21c3e4e
  modified: 2026-11-05T19:40:10.023Z
---

On 2026-11-04 the user corrected the framing. Sensei's main goal is to **learn ML engineering in general, for real**; understanding the Ronda de Diseño is one consequence, not the target. Sensei is TrueML's main app together with the Dojo.

They also felt the lessons were too thin compared with the Ronda modules. Measured: ≈ 4.3k words per lesson with no calculators or exercises, against ≈ 14k words, ≈ 7 calc blocks and ≈ 18 tables per Ronda module.

**Why:** they want depth comparable to the Ronda. They said that if the gap isn't normal, refine the goals and add more info.

**How to apply:** use the lesson standard in apps/sensei/GUIA-CONTENIDO.md §3:
- 8–11k words in two passes (`[extra]` sections): essential ≈ 45–60 min, total ≈ 65–85 min (it started at 7–10k)
- ≥ 2 Ronda-engine diagrams and ≥ 3 figures
- ≥ 2 interactive calculators and ≥ 3 `:::cuenta` worked calculations
- real-run Python (stdlib only)
- sections for «Errores comunes» and «En la vida real» (C01 + ≥ 2 other cases)
- 8–12 exercises with step-by-step solutions

Never frame lessons as "so you can read the Ronda". Frame them as "so you understand it". Related: [[project-sensei]], [[feedback-explain-from-zero]].
