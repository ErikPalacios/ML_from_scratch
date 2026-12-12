---
name: project-cheat-sheets
description: "Cheat sheets ML" static app (apps/cheat-sheets) on Vercel — home for the 9 study sheets (estimaciones … vLLM); the user adds more over time
metadata:
  type: project
---

Created 2026-10-18 at the user's request: "juntarlos en una sola app… le agregaríamos más cheat sheets más adelante". It lives in apps/cheat-sheets.
- **Vercel:** project `cheat-sheets-ml` (team erikpalacios-projects), https://cheat-sheets-ml.vercel.app.
- **Deploy:** from the MAIN checkout's apps/cheat-sheets, which is linked there. `vercel link` also wrote a `.env.local` with an OIDC token; it is ignored by git and by `.vercelignore`. Run `npx vercel --prod --yes`, then verify by matching the `BUILD` in `/sw.js` with the local dist/sw.js.
- **How it works:**
  - `sheets.json` has one entry per sheet, and each sheet lives in `sheets/<id>/` (the final HTML with MathML plus the PDF; sources in `fuentes/`).
  - `tools/build.mjs` builds `dist/` with no dependencies: the cover page, `/<id>/` pages with a back bar, and a service worker that makes it work offline after the first visit.
  - `npm run check` verifies 375/768/1024 and dark widths and the offline pages. It uses ml-system-design's browser-check.mjs and a local server that runs inside check.mjs, so it must spawn asynchronously.
- **Sheets:**
  - **Formulario de estimaciones:** artifact https://claude.ai/artifact/HqhQ7EuTWiWJzSdeLzdNZs (v2 fixed its phone overflow). Its TeX→MathML render step was never saved; reuse the `build` mode of gen-docker.mjs.
  - **Docker:** artifact https://claude.ai/artifact/5TtQiC5A8RMVEjGhksL8Cp (v5, declares the `downloads` capability). `gen-docker.mjs build` writes the site page plus `fuentes/out/artifact.html`.
    - Since 2026-10-28 (commits 6bbcded, d467b7c) it has a production-style **Generador de Dockerfile**: decisions on top, a docked live panel below. The user asked for it to feel like a production app, not a teaching widget.
    - The logic is in `fuentes/generador.mjs`: a pure `generate(config)`, with the version/tag table and the text fragments at the top. Tests are in `generador.test.mjs` (16 tests over 452k combinations; ~2.5 min).
    - Live lint uses the sheet's 16 revisor rules and is context-aware: HEALTHCHECK/EXPOSE count as "no aplica" for workers and training.
    - Downloads differ by host. Inside the artifact, a .zip goes through `claude.use("downloads")`, because the allowlist rejects extensionless filenames. On the site, files download as Blobs.
  - **Kubernetes** (id `kubernetes`, 2026-10-21): same format as Docker, written in plain language with the same concepts (the user asked for this: "lenguaje simple pero mencionando los mismos conceptos"). It has a pod diagnoser, a YAML reviewer with 18 rules (js-yaml from cdnjs, cached offline by the sw.js `hojas-cdn` cache) and an error quiz, checked against Kubernetes 1.37. Artifact https://claude.ai/artifact/Fc6hfHbZTTEp5pVZB91vn8. Regenerate with `fuentes/gen-k8s.mjs build`. Key facts found: on containerd a missing command gives StartError/128, not 127; EKS adds the GPU toleration automatically.
  - **Git y GitHub Actions** (id `git`, 2026-10-22): plain language, with 24 before/after commit-graph panels, git labs actually executed with git 2.50.1, two illustrative C01 workflows (gateway with OIDC→ECR and the 7-char SHA tag; triton-modelo on a self-hosted T4), a workflow reviewer with 18 rules, a diagnoser and a quiz. Artifact https://claude.ai/artifact/T26tVyueqP36G5FHP78JMt. Regenerate with `fuentes/gen-git.mjs [build|pdf]`. Facts verified for 2026: new repos use a new OIDC `sub` format with IDs; PRs opened with GITHUB_TOKEN wait for approval; environment reviewers on private repos need Enterprise. Image tag must use `git rev-parse --short=7` (fixed in the Docker and recorrido sheets too).
  - **De PyTorch a Triton** (id `triton`, 2026-10-22): plain language. Uses C01's real files and measured numbers (24,532,532 params: 98/49/24.5 MB; FP16 mean |Δlogit| ≈ 1.3e-2). Covers TensorRT 10.3 (C01, NGC 24.08) vs 11.x (current: `--fp16` removed; AutoCast needs `--keep_io_types`). CPU labs ran in the repo .venv (torch 2.14.0); GPU labs are omitted. Has a config.pbtxt reviewer with 18 rules and its own offline parser, a diagnoser and a quiz. Artifact https://claude.ai/artifact/JhJjCxi1cLW3UzmWkLoSJP. Regenerate with `fuentes/gen-triton.mjs [build|pdf]`. Next suggested sheet: Prometheus + Grafana.
  - **El gateway: FastAPI en producción** (id `gateway`, 2026-10-22):
    - Plain language, built on C01's real gateway files.
    - Covers async vs threads (asyncio.to_thread uses its own min(32, CPUs+4) pool, not AnyIO's 40), C01's three admission gates, the 15 + 20 + 10 = 45 s shutdown, and requests cancelled at drain end becoming 500s.
    - Python code reviewer with 18 heuristic rules (W1's scanner ported exactly), plus a diagnoser and a quiz.
    - Artifact https://claude.ai/artifact/S1AHhHCmDChN5X2vBRXtZY. Regenerate with `fuentes/gen-gateway.mjs [build|pdf]`.
    - 
  - **Prometheus y Grafana** (id `prometheus`, 2026-10-23): from zero, in plain language. Analogies: odometer (counter), fuel gauge (gauge), the nurse's rounds (scrape). Facts verified:
    - the default `scrape_interval` is 1m (C01 uses 15s; the Operator 30s);
    - the 4× `rate` window is Grafana's `$__rate_interval` rule, not Prometheus's;
    - C01's SLO is p99 ≤ 200 ms and 99.9 %/30d, with burn rates 14.4×/6×/1×;
    - Triton counters lack `_total`.

    Has a rule-file reviewer with 18 rules (0 findings on C01's alerts.yml), a diagnoser and a quiz. Artifact https://claude.ai/artifact/MReagk1Nj5Af46wD93TgjE. Regenerate with `fuentes/gen-prom.mjs [build|pdf]`.
  - **Serving de LLMs con vLLM** (id `vllm`, 2026-10-25; deployed, prod BUILD cd11f58b67a0):
    - Built on C10's real files, which pin vLLM v0.30.0; v0.32.0 was current. Has a diagnoser, a VRAM/KV calculator ported from vram_calc.py (20 checks run in node and Chrome) and a quiz of 26 real messages; all 15 labs were run.
    - Artifact https://claude.ai/artifact/CcSC4SMLsXWyWbhmChNMxv. Regenerate with `fuentes/gen-vllm.mjs [build|pdf]`.
    - Facts verified: `gpu_memory_utilization` defaults to 0.92 since v0.20; `max_tokens` is only an upper bound since v0.32; V1 doesn't log preemptions; `priority` under fcfs isn't validated in code; the startup log line is "GPU KV cache size: N tokens".
    - The course/C10 issues it found were fixed the same day (course commit 11b3304), including the C10 gateway bug: a streamed abort before the first token is now a 502, not an empty 200.
  - **2026-10-25 fixes across all sheets** (commits 1f76638, 36c79b0; prod BUILD f5a5cb1b6cea; every claude.ai artifact republished):
    - JetBrains Mono ligatures are off in every generator. The `font:` shorthand resets them, so the rule must come last (-> was drawn as an arrow, != as ≠).
    - The sheets follow the corrected course: M10 in the README's order; S3 overwrites need a bucket policy with If-None-Match plus the manifest's sha256; `--short=7`; C01 is 24.5 M params (49 MB in FP16).
    - The formulario's print CSS no longer clips table cells: its PDF went from 20 to 12 pages.
    - The formulario has no out/artifact.html: build one from the page by stripping doctype/html/head/body.
  - **Del dato a producción** (id `recorrido`, 2026-10-20): C01 end to end as a metro map (12 stations, 4 speed lines, transfer stations), 23 tool cards that say whether each tool is programmed, configured or operated (the user asked for this because they didn't know what Kubernetes was), 4 patterns vs C01, mini-maps for C02–C15, and a 24-symptom quiz. Artifact https://claude.ai/artifact/EmQ4ZZaozYMHeRUdXZf2qB. `fuentes/gen-recorrido.mjs [pdf]` writes the page, `out/artifact.html` and the PDF. Content came from 4 writers plus 3 fact-checkers who used C01's README order: the model pipeline builds the Triton image on a T4 before the registry.

The course links to the site (2026-10-18, course artifact v21, deployed): a sidebar item "Cheat sheets ↗" at the end of Parte 4 (const CHEAT_SHEETS_URL in js/app.js; updateNavMarkers skips items without data-id) and connect callouts in ref-comandos (docker), m05 (dockerfile-ml) and c01 (estimaciones). A new sheet that fits a course page deserves the same kind of callout.

**Why:** the user studies on phone and tablet and wants every cheat sheet in one place. Earlier they asked for sheets about job-level tools (Docker done; others from the 12-tool list may follow).

**How to apply:** a new sheet means:
1. Write the content.
2. Fact-check it with parallel reviewers, as for Docker; see [[project-ronda-diseno-ml]].
3. Generate the HTML and print the PDF.
4. Add it to sheets.json and run `npm run check`.
5. Commit and fast-forward main, then deploy (only when the user asks).
