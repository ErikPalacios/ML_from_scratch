---
name: feedback-dojo-design
description: "From now on everything new uses the TrueML Dojo design (tokens, look, glass-T logo); add the logo where it fits naturally, never forced or invasive"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 449c4212-4281-4327-9011-ef392db65fb8
  modified: 2026-11-04T06:15:54.539Z
---

Everything built from now on uses the TrueML «Dojo» design that was implemented for the Dojo (formerly the Taller de AI Engineer). The user asked for this on 2026-11-04.

**What the design is:**
- The `--tm-*` tokens for light and dark mode.
- The grid background and a sticky bar with the 6-color stripe.
- Cards with radius 20, monospace labels and yellow 3D buttons.
- The glass T logo.

**Where it lives:** `apps/trueml/` is the single source (2026-11-04):
- `trueml-mark.js` (byte copy of the Claude Design generator), `etapas.json`, `lib.mjs` (build helpers: marca, miniT, franja, selectorTema), `tokens.css` and `cliente.js` (data-attribute browser script).
- `node apps/trueml/sync.mjs` copies it into each app's `vendor/trueml/` (each app deploys alone from its folder) and writes `apps/portada/data/dojo.json`.
- `--check` catches drift. Consumers so far: taller-ai (Dojo) and portada.

**Logo rule:** add the TrueML T wherever it fits naturally, e.g. the brand in the bar, a hero, a stage marker. Never force it or make it invasive.

**Why:** the user approved this look as the brand (TrueML, with the Dojo as the training app) and wants every app to feel like one system.

**How to apply:**
- Use this design for new pages, sections, apps and redesigns, instead of each app's old style.
- Reuse the existing tokens and the generator; don't invent a new palette.
- Light the T stage that matches the content when it makes sense: Datos 1–2, Modelo 3–5, API 6, Contenedor 7–8, Orquestación 9–10, Monitoreo 11–12.
- If a place is too small or busy for the logo, leave it out.
- Related: [[project-taller-ai]], [[project-public-launch]], [[feedback-cheat-sheet-style]].
