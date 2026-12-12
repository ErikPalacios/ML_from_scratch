---
name: feedback-calculadora-encargado
description: 2026-12-08 the user left the session in charge of chaining all 8 phases of the Arma calculator unattended
metadata:
  type: feedback
---

On 2026-12-08 the user said «sigue lanzando fases hasta que acabes, te dejo de encargado» about the calculadora «¿Qué servidor necesito?» ([[project-simulador-servidores]], plan docs/plan-calculadora-servidor.md). Same pattern as [[feedback-arma-encargado]].

**Why:** the user went to sleep and wanted the work to keep going.

**How to apply:** don't ask; one fresh session per phase, sequential; each phase merges to main + pushes and is verified live ([[feedback-deploy-each-phase]]); next phase starts from main. Progress in ~/Library/Application Support/Claude/side-session-notes/calculadora-servidor/orquestacion.md.
