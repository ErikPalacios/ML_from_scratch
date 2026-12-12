---
name: project-videos-tutoriales
description: "7 explainer videos (Sensei, Dojo, tablero tutorials + 4 short samples) from apps/video-portada/src/tutoriales, embedded on every app home with chapters, live since 2026-11-19"
metadata:
  node_type: memory
  type: project
  originSessionId: 5d856ac2-c63f-4dc5-90fb-0ca67e7bac76
  modified: 2026-11-19T16:35:16.378Z
---

On 2026-11-19 I built 16:9 "cómo se usa" videos in apps/video-portada (branch claude/herramientas-videos-explicativos-e196db, merged to main 526fc29). There are full tutorials for Sensei (2:33), Dojo (2:21) and the tablero demo (2:18), plus ~30 s samples for the Transformer lab, Atlas, Ronda and cheat sheets. That branch also merged in the unmerged Instagram reels branch (claude/happy-shamir-61bf0d).

The videos have on-screen captions and synth music, no voiceover. The user asked for "muy bien explicado" and the macOS voices sound robotic. Timing comes from marks written while recording (src/marcas.json).

Renders live in out/tutoriales/ (gitignored), with 720p copies in out/tutoriales/720p/. Web copies go to each app at <static>/video/como-se-usa.{mp4,jpg} via tools/tutoriales-web.mjs (DESTINOS map). The 3 tutorials have clickable chapters. Every service worker skips .mp4.

**Why:** the user wanted each tool explained, with the most detail for Sensei, the Dojo and the tablero.

**How to apply:** after re-rendering, run tutoriales-web.mjs and rebuild the apps. A possible follow-up is vertical cuts. Re-record takes when an app's UI changes. Related: [[project-public-launch]], [[feedback-reels-no-promo]], [[feedback-deploy-branch-divergence]].
