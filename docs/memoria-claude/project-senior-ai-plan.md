---
name: project-senior-ai-plan
description: "User's 16-week plan to become Senior AI Engineer: finish App 2, build+operate the repo 'Servidor con cicatrices', then ML Coding Dojo; no SaaS"
metadata:
  type: project
---

Decided 2026-09-29 after a multi-agent judge panel. Plan PDFs live in docs/ of worktree senior-ai-engineer-projects-595a16 (branch claude/senior-ai-engineer-projects-595a16): plan-senior-ai-engineer.pdf (overall plan, 7 repo phases, SaaS decision, templates) and distribucion-tiempo-16-semanas.pdf (daily/weekly time split; supersedes the calendar table of the first PDF). HTML sources beside them; rebuilt with headless Chrome --print-to-pdf.

Key decisions: (1) next piece is a public repo "Servidor con cicatrices" (own CV model, FastAPI+ONNX+Docker, k6 load tests, Prometheus/Grafana, two blind injected incidents with postmortems, canary/shadow/rollback, deployed on a ~5 USD/month VPS) with **inverted roles**: Claude writes SPEC + failing tests + reviews; the user writes all app code. (2) No SaaS as portfolio. (3) App 2 cases c10–c13 go light. (4) ML-from-scratch katas + LeetCode at lunch, starting now. (5) ML Coding Dojo (Pyodide SPA) after repo. (6) Start applying week 9. Base assumption ~18 h/week (user seems to work full time; not confirmed). Plan v2 (2026-09-30): course phases 1–8 done, 9 in progress; week 1 starts when phase 9 ends: Mon repo phase 1 SPEC+tests, Thu course phase 10; course phases 11–13 in weeks 2–3; case practice c02–c13 one per slot from week 4. User understands the three kinds of time (Claude builds/you supervise; you study; you build).

**Why:** gap to senior is operating a real system, debugging under pressure, and producing code under the clock.

**How to apply:** when the user starts the repo, create its CLAUDE.md with the inverted-roles rule and do not write app code for them. Related: [[project-ronda-diseno-ml]], [[user-profile-mle-prep]], [[feedback-no-invented-codes]]

**Update 2026-10-06:** the repo's use case is now an assisted grader for the user's university calculus homework (integrals): phone photos → own YOLO detector (exercises, answer box, name zone redaction) → image-to-LaTeX transcription behind a provider interface (local VLM on a home RTX 2060 worker that pulls jobs, plus external API with circuit-breaker fallback) → **LLM rubric grading with mandatory partial credit is the main grader**; SymPy only supports. Human-in-the-loop review UI; promise is "review ~3× faster", never "detect AI". Source doc: worktrees/reporte-evaluacion-programacion-996e82/docs/proyecto-evaluador-tareas.md. Roles stay inverted. Also decided in conversation: course build and Dojo build are out of the user's plan (Claude Code does them separately); course study is "por módulos" and the user has read no module yet; real time ≈ 3–4 h weekdays + 3–4 h Saturday + 1 h Sunday, losing one weekday every 1–2 weeks (≈ 20 h/week effective). The user wants to understand changes before any PDF is regenerated.

**Plan v3 (2026-10-06):** 18 weeks, full scope, week 1 = Mon 2026-10-12; repo phases 1–10 mapped in docs/plan-diario.md (the daily plan meant to be pasted into new sessions; it supersedes the PDFs' calendars). Apply from week 13 (Jan 4, after holidays); semester ends Nov 28 (week 7): collect real data offline this semester if permission arrives, real use in shadow next semester. Similarity/off-syllabus signals deferred past week 18. Pending from user: 2060 VRAM, university permission, next semester start, holiday hours.
