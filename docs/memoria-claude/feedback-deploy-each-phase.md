---
name: feedback-deploy-each-phase
description: "Standing OK to publish each finished app phase to production; since 2026-11-17 that means merge to main + git push (Vercel is Git-connected)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: daf496a5-1ff5-4ce9-8c15-d9291f3225e3
  modified: 2026-11-17T17:27:07.737Z
---

The user asked (2026-11-13): "Cuando termine cada fase también la subes a vercel por favor!" Each finished phase (Sensei, IA Privada, Dojo…) goes live after its commit and browser check, and the live site is verified against the build (sha / BUILD of `/sw.js`).

**Since 2026-11-17 the way to publish changed:** all 9 Vercel projects of the repo are connected to GitHub (`ErikPalacios/ML_from_scratch`, Root Directory = the app folder, production branch `main`, build skipped when the folder didn't change). Production = what is on `main`. The user said "Sí, a main" and "Sí, push" that day and asked for this flow so a deploy from a stale branch can't wipe live work again.

**Why:** the user wants every phase live as soon as it's done, without being asked each time; manual `vercel deploy --prod` from unmerged branches wiped the portada video.

**How to apply:** closing a phase = fast-forward/merge the branch into `main` (check the main checkout's uncommitted files aren't touched) + `git push origin main`, then wait for Vercel and verify the live files. Don't use `vercel deploy --prod` by hand except as an emergency, and say so. Creating new Vercel projects still needs a mention. Related: [[feedback-deploy-branch-divergence]], [[feedback-workflow-authorization]], [[project-usage-limits-fable]].
