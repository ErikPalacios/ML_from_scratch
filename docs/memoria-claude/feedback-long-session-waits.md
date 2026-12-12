---
name: feedback-long-session-waits
description: long sessions cost ≈2 % of the 5h window per turn just rereading context; hand waits across window resets to a fresh short session
metadata:
  node_type: memory
  type: feedback
  originSessionId: b5468bca-35b7-4744-a0be-73cb46ff7510
  modified: 2026-11-13T23:09:53.049Z
---

A session with a large context (≈120k tokens) spent ≈ 2 % of the 5-hour window on a few short chat turns. The user noticed and asked (2026-11-13) to open a new session or optimize.

**Why:** every turn and every tool call rereads the whole context, and that counts against [[project-usage-limits-fable]].

**How to apply:** when work has to wait for a window reset, or the rest is a long orchestration, hand it to a fresh session with a compact brief. Put the briefs in the shared notes folder, not in the session-private scratchpad. Avoid waking a long session again just to relay.
