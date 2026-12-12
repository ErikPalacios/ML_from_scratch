---
name: feedback-phase-size-usage-limit
description: "Each content phase of Ronda de Diseño ML must fit in one 5-hour usage window — small phases, content-focused review"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1f5dd9f4-b544-45af-9c8b-b92ae2aea7a5
  modified: 2026-09-28T13:30:51.474Z
---

Keep each phase small enough to finish (build + review + publish) within one 5-hour usage window. Phase 1 (shell + m01 + c01 + 9-dimension review) hit the limit right at the end (~1.5 h build agents + ~1.1 h review agents, ~9.5M subagent tokens).

**Why:** the user explicitly asked (2026-09-28) that phases not run into the 5-hour limit; the roadmap was re-split from 8 to 13 phases (≈ 3 modules, or ≈ 2 cases, per phase; a cheat sheet counts as half a module).

Phase 2 (m02–m04, 2026-09-28) with that recipe: build 3 agents ≈ 29 min / 1.2M tokens + review 5 reviewers + 3 verify-then-apply fixers ≈ 23 min / 2.0M tokens — comfortably inside one window. Phase 3 (m05, m06, ref-comandos): build ≈ 36 min / 1.5M + review ≈ 26 min / 1.9M. Case phases are ~2× heavier: phase 5 (c02+c03, 4 build agents + 6 reviewers incl. code runs + 4 fixers) ≈ 53 + 50 min / 5.9M tokens and hit the limit when chained right after phase 4 — don't chain a case phase after another phase in the same window; for new cases also add a cross-page 'other' fixer step and write shared facts into SPEC first. Phase 7 (1 module + 1 case: 3 build agents ≈ 51 min / 1.2M tokens; 5 reviewers + 3 fixers + 1 cross-page fixer ≈ 38 min / 2.1M) fit comfortably — module+case is a good phase size. Reviewers found 57 issues, all applied. Before starting a phase, check plan usage (get_usage): on 2026-09-29 the weekly all-models limit was at 93 % after phase 7, and the user chose to wait for the weekly reset rather than start the 2-case phase 8 or switch agents to another model. On 2026-10-01 the user asked to chain phases 8→9→10: phase 8 (2 cases) build ≈ 70 min / 1.9M + review ≈ 38 min / 3.0M; phase 9 (2 modules + cheat sheet) build ≈ 31 min / 1.2M + review ≈ 25 min / 2.0M, run in parallel with phase 8's review — that pushed the 5-hour window from ≈ 6 % to ≈ 72 %, so phase 10 waited for the reset. Rule of thumb: a 2-case phase ≈ 5M subagent tokens ≈ 40–50 % of a 5-hour window.

**How to apply:** follow the 13-phase roadmap in js/content/catalog.js. For the review step, keep only the content dimensions that found the serious bugs in phase 1 (technical accuracy, numbers/arithmetic, reference code run+review, senior-interviewer bar); drop UX and future-readiness reviewers unless the shell changes. Commit after build and after fixes so a limit hit mid-phase loses nothing.

Related: [[project-ronda-diseno-ml]], [[user-profile-mle-prep]]

Problem-bank sections (2026-10-14): 4 parallel content writers (~650–690k tokens each, 58–108 min) took the 5-hour window from 17 % to ≈ 81 %; reviewers then use ~320–450k each. Check get_usage after the writers; if the window is near 80 %, pause running agents with TaskStop and resume them after the reset with SendMessage (context and on-disk edits survive), using a background `sleep` until the reset time as the wake-up timer.

Phase 14 (2026-10-15, cases c14+c15 with the phase-8 recipe: 4 build agents, ≈ 94 min, 2.1M subagent tokens) took the 5-hour window from 3 % to 94 % by itself — far more than the earlier ≈ 40–50 % rule of thumb. Plan a 2-case phase as build in one window and review + fixes in the next (set a background sleep to the reset time, then launch the review).
