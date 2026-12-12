---
name: project-dominio-trueml
description: trueml.app bought on Vercel 2026-11-19; subdomain per tool; old *.vercel.app hosts migrate localStorage via /mudanza.html
metadata:
  node_type: memory
  type: project
  originSessionId: b95a31b1-f162-4204-8e55-cc80e35d794e
  modified: 2026-11-19T19:57:02.898Z
---

Domain **trueml.app** bought by the user on Vercel (registrar + DNS = Vercel) on 2026-11-19. Map:
trueml.app (+www → apex) = portada (project ml-desde-cero) · sensei. = sensei-ml · dojo. = taller-ai-engineer ·
ronda. = ronda-diseno-ml · hojas. = cheat-sheets-ml · atlas. = atlas-arquitecturas · transformer. = laboratorio-transformer ·
tablero. = tablero-ml-demo (public demo). The private tablero-ml stays on tablero-ml-hazel.vercel.app (no SEO, Claude Code token API).

Old *.vercel.app hosts: vercel.json sends bots a 301, humans to /mudanza.html (apps/trueml/mudanza.js, synced to vendor/trueml),
which carries localStorage to the new host in the URL fragment; each SW self-unregisters on the old host. Commit eca991a.

**Why:** localStorage is per-origin; a plain 301 would have lost everyone's progress.
**How to apply:** new apps need the same redirects + mudanza copy in their build; after a few months the mudanza can become
plain 301s. trueml.com is owned by a domain reseller (DropCatch) — say "trueml punto app" in reels.
Cheat-sheet PDFs and rendered videos still print the old URLs (they redirect); reprint/re-render only when touched anyway.
Related: [[project-public-launch]], [[project-trueml-redesign]].
