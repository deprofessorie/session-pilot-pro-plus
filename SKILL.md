---
name: session-pilot-pro-plus
description: Ultra-lightweight (<180 tokens) agent memory and cost control router.
license: MIT
metadata:
  version: "3.1.0"
---

# Session Pilot Pro Plus (Mother Engine)

Compact agent memory, cross-agent junction hub & cost control router. Load details from `references/`.

## Conventions
1. **Boot & Memory:** `SP boot --quiet` verifies all-agent integration before skills load; `SP recall` loads state; `SP save --done X --next Y [--ponytail M]` checkpoints; `SP mark-done` finishes.
2. **Cross-Agent Junctions:** `SP sync <name|path> [--kind skill|agent|plugin|tool]` prompts to junction across all installed agents (`SP agents` lists them) & records compact index in memory (`SP registry`).
3. **Budget:** `SP budget "<text or file>" [--limit N]` estimates prompt tokens before spend.
4. **Routing:** `SP find "<keywords>"` queries compact memory first (min tokens); `SP tier-check "<task>"` triages T0..T3.
5. **On-Demand Modes (`references/`):**
   - `SP ponytail [lite|full|ultra|off]` — Minimal diff & transparency note (`references/ponytail.md`).
   - `SP fact [set|get|list|delete]` — Repo micro-skills bank (`references/facts_microskills.md`).
   - `SP loop-guard` — Checkpoint repetition cycle breaker (`references/tool_prune_loop_guard.md`).
   - `SP compact` & `SP caveman [on|off]` — Compaction & dense dialect (`references/compression_dialects.md`).
   - `SP memory [write|read|sync|list]` — Cross-agent memory & handoff (`references/memory_sync.md`).

## Lean Mode (Always Active)
Answer directly. Quote targeted lines. Zero filler. Redact secrets.
Think in <=3 short bullets before editing code; when proposing patches in chat, output only unified `git diff` blocks with 0 conversational explanation.
