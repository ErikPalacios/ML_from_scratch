---
name: feedback-reels-no-promo
description: "Instagram reels for TrueML should not feel like ads; user prefers a character who explains something interesting first, then mentions TrueML"
metadata:
  node_type: memory
  type: feedback
  originSessionId: f82bc09a-8e69-4611-a6b4-84f869b8806f
  modified: 2026-11-17T05:07:38.336Z
---

The 7 product-showcase reels (apps/video-portada/src/reels/, commit 7e1b3e3, 2026-11-16) looked great but the user felt they read as "someone selling me something" that people scroll past. The user prefers edutainment: a recurring character that hooks attention, explains something genuinely interesting about ML, and only then introduces TrueML.

**Why:** promo-style reels get skipped; value-first content earns the view.
**How to apply:** for social content, lead with the idea/explanation, keep TrueML as a short soft mention at the end; plan with the user before producing. Working guide (2026-11-19): `apps/video-portada/INSTAGRAM.md` — rules, formats, how to make a reel, caption template, publishing is manual by the user; recurring character still to be defined with the user. Instagram work stays in this repo, one short fresh session per piece. **No automation for now (user, 2026-11-19):** stage 1 = plan every piece together (2–3 ideas → user picks → script approved → render → log what changed and why in INSTAGRAM.md §8 «Gustos y humor»); Claude gains autonomy (stage 2 propose alone, stage 3 batches) only when the user says so; publishing always by the user. Related: [[project-public-launch]], [[feedback-explain-from-zero]].

**Update 2026-11-20:** preferred tone is now satire of the gap between "I know ML / I vibecode" and "I get hired / pass the interview" (Turbo fails an interview or job, Debug gives "lo que debiste responder") — all taste details live in INSTAGRAM.md §8, which every new reel session must read first. Kickoff for a new session: «Reel nuevo: <idea>. Lee apps/video-portada/INSTAGRAM.md». User approved batch 10–15 made without them, so for small batches Claude may pick ideas/scripts when the user says so, but default is still: propose 2–3 ideas, user picks.
