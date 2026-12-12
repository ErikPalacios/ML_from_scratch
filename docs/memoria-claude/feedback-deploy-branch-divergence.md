---
name: feedback-deploy-branch-divergence
description: "Before redeploying any app, check its live prod deploy isn't from another branch with work missing here (nothing is merged to main)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 62e33ad2-7ee8-4591-96d1-e3e8588d2da5
  modified: 2026-11-17T16:21:46.802Z
---

Work lives on many unmerged claude/* branches and each Vercel project is deployed by hand from whatever worktree runs `vercel deploy --prod`. On 2026-11-17 redeploying the portada (ml-desde-cero) from the Dojo branch wiped the hero video, which only existed on `claude/portada-video-hero-deb7a9`; it was restored by merging that branch and redeploying.

**Why:** a deploy from a branch that lacks another branch's deployed commits silently removes those features from production.

**How to apply:** before `vercel deploy --prod` of an app, compare the current production page (`vercel curl / --deployment <url>` for the previous deploy) with the local `dist/`, or list `git log HEAD..<other branches> -- apps/<app>`; if another branch has unmerged commits for that app, merge them first or ask. Applies with [[feedback-deploy-each-phase]].
