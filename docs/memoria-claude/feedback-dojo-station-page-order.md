---
name: feedback-dojo-station-page-order
description: "Dojo station/practice pages follow \"lo vital al frente, todo lo demás oculto\": hero → arranque → rondas → guiado (concepts + precálculos inside each step, closed) → solo → romper → repaso → contexto opcional (closed); applies to every new station/branch page"
metadata:
  node_type: memory
  type: feedback
  originSessionId: bd64f3cd-c2f4-4a2d-abe7-78dc75ac90df
  modified: 2026-11-17T06:27:02.193Z
---

On 2026-11-17 the user asked for a new order on every Dojo page (`apps/taller-ai`). They sent a template, `versionado-orden-A.html`, and asked that it apply to all stations, including the from-scratch practices. Every new station page or branch station page (for example, IA Privada) must follow it:

1. **Hero, minimal.** Title, the objective in one sentence (`pregunta`) and a single «Empezar» button that goes to #arranque. No counters and no anchor bar.
2. **#arranque «Arranca en 3 pasos».** First «Necesitas» (the requisitos), then: download the kit, bring up the world (the startup commands live in ONE place) and `verificar.py mundo` with «Listo cuando». Paso 0 is not shown as a Guiado step: its outputs, notes and «ojo» go in the closed collapsible «¿Algo falló al levantar?».
3. **#rondas «¿Ya está corriendo? Elige cómo practicar».** The four rounds with their prompts, starting with Construir con ayuda.
4. **#guiado.** From paso 1, with a link back to #arranque. Each step carries «Conceptos de este paso» and «Precálculo(s)», both closed. The station JSON decides which go in which step, with `en_pagina` on each step; without it, `repartir()` in `tools/schema.mjs` places them.
5. **#solo, #romper and #repaso** stay as they were.
6. **«Contexto opcional», at the end and all closed.** It holds dónde estás, el escenario, the full glossary, nube vs. local, what the kit brings vs. what you write, and the kit's CLAUDE.md. The cheat sheet and Sensei links go at the end.

**Practices from scratch:** same order. The arranque is their setup step (field `arranque.paso`) or the commands to return to the previous practice's folder (`arranque.code`). Their Guiado and Solo prompts go together at the front. Their own new concepts and their precálculos go inside each step.

**Why:** the user wanted whoever arrives to start practicing right away, without wading through theory first. The design does not change: the same `--tm-*` components, reordered (see [[feedback-dojo-design]]).

**How to apply:**
- Don't rewrite content: move it.
- When a concept or precálculo doesn't clearly fit a step, ask the user before deciding.
- The kits and their GUION.md keep paso 0.
- From a new worktree, run `vercel link --project taller-ai-engineer` before deploying. Without it, `--yes` creates a new project.

Context: [[project-taller-ai]].
