---
name: project-donaciones-kofi
description: Ko-fi donation button (ko-fi.com/trueml, paid via PayPal) live in all 8 TrueML apps since 2026-11-19; where the URL lives
metadata:
  type: project
---

2026-11-19: the user is launching TrueML and starting Instagram content, and wanted donations "a ver si cae algo". They chose **Ko-fi** (ko-fi.com/trueml, paid out via their PayPal; the page title shows their name). The «Invítame un café» button is in all 8 apps: a card #apoyar on the portada plus a footer link, the footers of the Dojo, Sensei, hojas, transformer lab and tablero (English: "Buy me a coffee"), and the Ronda/Atlas sidebars. The privacy notice mentions Ko-fi/PayPal.

The URL lives in two places, `apps/trueml/lib.mjs` (DONAR_URL, donar()) and `apps/trueml/piezas.js` (TrueMLDonar, [data-tm-donar]), and `sync.mjs` fails if they differ. Commit e753990 on main.

**Why:** this is the donation part of phase 7 of [[project-public-launch]], brought forward.
**How to apply:** to change the link, edit both constants and run `node apps/trueml/sync.mjs`. Open points told to the user: Vercel Hobby is "personal or non-commercial" and the current docs say nothing about donations (ask support or go Pro if money comes in steadily); donations to an individual are income for the SAT.
