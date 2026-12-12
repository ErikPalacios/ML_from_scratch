---
name: project-turbo-reels
description: Turbo hamster + Debug duck reels 08–18 (paused); since 2026-12-10 the user is moving to on-camera content of themself instead
metadata:
  node_type: memory
  type: project
  originSessionId: 8774be2d-14b4-48a5-bfe5-52dd0dc52ab2
  modified: 2026-11-20T17:01:23.889Z
---

**Status 2026-12-10:** the user stopped making Turbo reels and is working on content where they appear on camera themself (still in progress). Don't propose new Turbo reels unless asked; the no-promo / explain-first rule ([[feedback-reels-no-promo]]) still applies to the new content.

IG reels had recurring characters since 2026-11-20: **Turbo** (cute hamster programmer, rude, squeaky voice, "el que la riega") and **Debug** (rubber duck, calm narrator voice). Design/code lives in apps/video-portada/personaje/turbo.mjs (shared SVG builders) and src/reels/personajes.tsx; the full workflow (voice, tastes log) is in apps/video-portada/INSTAGRAM.md §1–§3, §8.

User pays **ElevenLabs Starter** (first month $1, then $6/mo, 40k credits; renews 2026-12-20); key in the main checkout's apps/video-portada/.env, never in chat. Voice mp3s are committed because they cost credits.

**Why:** user wants the character to feel alive; rejected deep gruff voice, wants squeaky; likes cute + rude contrast and silly butt humor.
**How to apply:** new reels reuse Turbo/Debug and tools/voz.mjs; read INSTAGRAM.md first. Reel 08 (overfitting) approved; merged to main (2f877d8) on 2026-11-20. Reel 09 (la T: training is 1 piece of 6, platillo vs restaurante) approved as-is, in main (4f0fcaf) 2026-11-20; voz.mjs supports per-reel velDebug to fit ~50 s. Render reels ONE process at a time — 14 parallel remotion stills froze the Mac and filled the disk. Related: [[feedback-reels-no-promo]].

**Batch 10–15 (2026-11-20):** user wants reels to be less "ML class" and more satire of the gap between "I know models / I vibecode" and "I get hired / pass the interview" (Turbo fails an interview or job, Debug gives "lo que debiste responder"). Chosen: 10 presume-99 (baseline), 11 vibecoding, 12 diseño de sistemas, 13 Docker vs K8s en el CV, 14 estimaciones, 15 portafolio Titanic. Made in 6 parallel sessions, renders serialized with lock dir `.claude/render.lock` (worked well); user approved the whole batch and it is in main (fe1949f, 2026-11-20) with §7/§8 updated. Merging parallel reel branches: reels.json breaks with union merge — rebuild it from base + each branch's appended entry.

**Batch 16–18 (2026-11-21):** from a viral news post (vibecoded app leaked keys via VITE_ prefix; bots hit /.env 212× in 2 weeks): 16 llaves-filtradas (→ Dojo), 17 tokens (sequel; → Laboratorio Transformer), 18 atlas-vit («una foto = 196 palabras»; → Atlas). 3 parallel sessions, renders serialized with `.claude/render.lock`; merged + pushed to main (a9c1633). Merged reels.json with a base/ours/theirs "append at end" resolver (worked cleanly). Copies for the user go in ~/Desktop/TrueML-Instagram/<lote>/ (mp4, portada, txt). Pattern that worked: one news story → main reel + sequels that each carry the same thread to a different tool. ~35k ElevenLabs credits left.
**Voice rule (2026-11-21):** the Spanish TTS reads English words with Spanish letters and the user dislikes it — in dialog JSON write English words as they sound («ricuést», «qui», «tóquen», «transfórmer», «fróntend»; acronyms said as words in lowercase). Reel 18 fixed (659036e). Instagram "cropping" of reel 17 was not the file (identical to others) — it's the Instagram upload UI (Reel vs Publicación 4:5 crop).
