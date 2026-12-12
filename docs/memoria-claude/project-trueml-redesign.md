---
name: project-trueml-redesign
description: "Deployed 2026-11-04. The user asked to redesign every tool to TrueML (T where natural, better diagrams, \"que quede genial\"); Ronda done as the pilot, the other four by parallel agents"
metadata:
  node_type: memory
  type: project
  originSessionId: 449c4212-4281-4327-9011-ef392db65fb8
  modified: 2026-11-04T20:18:36.487Z
---

On 2026-11-04 the user asked to give the TrueML redesign to every tool, with the T where it fits naturally and better diagrams. Their words: «tómate tu tiempo, la prioridad es que quede genial».

**Pattern (set by the Ronda, commit 57171d2):**
- Keep each app's own token names, point them at `--tm-*` from `vendor/trueml/tokens.css`, then load a `css/trueml.css` skin last.
- Content sits as a sheet with 24 px corners on the grid background, with the 6-color stripe.
- The glass T is the brand, and a labeled T sits in the home hero; hovering the index lights the T's stages.
- Module headers show a mini T with that module's stages.
- Diagram nodes take the T stage colors, while lanes keep the colors that case captions name («Ámbar: datos», «Violeta: monitoreo»).
- No Google Fonts: system fonts only, fully offline.

**Shared pieces:**
- `apps/trueml/sync.mjs` now copies the system into every app (the tablero into `web/vendor/`).
- `apps/trueml/iconos.mjs` draws the app icons.
- `apps/portada/tools/og.mjs` renders TrueML social images for every app (commit c2970ed).

**Status (2026-11-04):** all five are redesigned and committed on branch claude/ai-engineer-learning-app-c9e379. The commits are:
- the Ronda (57171d2);
- icons and social images (c2970ed);
- the Transformer (d6e61ae);
- the Tablero (aef4c4d);
- the Cheat sheets (5749d1b);
- the Atlas (0c644fa).

Each app's tests and smokes are green, and each was reviewed in the browser pane.

**Deployed 2026-11-04** (the user said «Sí, despliégalas»). All eight Vercel projects went to prod from this branch, and every served file's sha matches the local dist:
- ronda-diseno-ml, atlas-arquitecturas, laboratorio-transformer, cheat-sheets-ml, tablero-ml-demo, tablero-ml (hazel), ml-desde-cero, taller-ai-engineer.
- Deploy without linking: `VERCEL_ORG_ID=team_2t7Q0nNKkUzL56slzD6U6gF7 VERCEL_PROJECT_ID=<id> vercel deploy --prod --yes` from the app folder. The project ids are in the other worktrees' `.vercel/project.json`; the real board's is in `ML_from_scratch/apps/tablero-ml/.vercel`.
- laboratorio-transformer has Root Directory `apps/transformer-lab`, so deploy it from the repo root. tablero-ml-demo deploys its `dist` folder.
- The Atlas embeds the lab at `/lab/` (`vendor/lab/index.html`). Rerun `npm run vendor:lab` whenever the Transformer changes; it was stale until commit 5694ce2. **Cheat-sheet PDFs reprinted with TrueML** on 2026-11-04 (commit 44c183d; the user asked), printed from served `dist/`. The build re-appends each sheet's `@media print` blocks after the skin; without that, the skin's screen paddings spill cards onto near-empty pages. Deployed to cheat-sheets-ml the same day (28/28 files sha-match, PDFs included).

**Decisions to remember:**
- **Tablero:** the map line color now means the T stage, not the cadence, which shows as text instead. Its UI labels changed: «Line (cadence)» became «Cadence», and «Stage» became «Section».
- **Cheat sheets:**
  - their figure violet stays more purple than `--p`, so it stays distinct from blue;
  - «verde = ok» stays a leaf green;
  - each sheet has `etapas` and `tono` fields in sheets.json.
- **Atlas:** light-mode amber was darkened to #8F6108 for contrast. Its big diagrams still shrink on a 375 px phone.

**Why:** the user wants every app to feel like one system ([[feedback-dojo-design]]).

**How to apply:**
- Check `git log` for which apps landed.
- When reviewing in the browser pane, the local python servers cache old files: refetch with `fetch(u, {cache:'reload'})` before reloading.
- Preview servers for every app are in `.claude/launch.json` (ronda 4323, atlas 4324, transformer 4325, tablero-demo 4326, cheat-sheets 4327).
- Related: [[project-ronda-diseno-ml]], [[project-cheat-sheets]], [[project-atlas-arquitecturas]], [[project-tablero-ml]].
