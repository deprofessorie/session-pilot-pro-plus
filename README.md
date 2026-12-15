<div align="center">

<img src="logo.svg" alt="Session Pilot Pro Plus Logo" width="104" height="104" />

# Session Pilot Pro Plus

**Stop paying the AI Context Tax.**  
*Ultra-lightweight (<180 tokens), zero-dependency session memory, repo fact bank, and cost-control router for AI coding agents.*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10+-green.svg)](https://www.python.org/)
[![CI: Automated](https://img.shields.io/badge/CI-Automated%20(Ubuntu%20%2B%20Windows)-blue.svg)](.github/workflows/ci.yml)
[![Tests: 46/46 Passed](https://img.shields.io/badge/Tests-46%2F46%20Passed-brightgreen.svg)](scripts/verify.py)
[![Reliability Audit: 30/30](https://img.shields.io/badge/Stress%20Audit-30%2F30%20Passed-brightgreen.svg)](tests/stress_audit.py)
[![SWE-bench Lite Pilot: -26.1% Tokens](https://img.shields.io/badge/SWE--bench%20Lite%20Pilot--26.1%25%20Tokens-0ea5e9.svg)](BENCHMARKS.md)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0%20(Pure%20Stdlib)-orange.svg)](adapters/)
[![Release: v3.1.0](https://img.shields.io/badge/Release-v3.1.0-purple.svg)](https://github.com/deprofessorie/session-pilot-pro-plus)

</div>

---

### Why Developers Switch to Session Pilot Pro Plus
Every time a coding agent restarts, compacts, or switches tasks, it burns thousands of tokens re-reading files, re-discovering `test`/`build` commands, and writing verbose diffs. **Session Pilot Pro Plus** fixes that in **under 180 base tokens**:

- **1-Turn Context Resume (`sp.py recall`):** Restores `done` / `next` checkpoints and project facts instantly—no re-scanning `git log` or directory trees.
- **Measured Real-World Savings:** Cut **-26.1% total tokens (-26.7% API cost)** in our live `SWE-bench_Lite` Gemini Flash-Lite A/B pilot and up to **-67.5%** in 15-turn modeled workflows ([see benchmarks](BENCHMARKS.md)).
- **Zero Dependencies & Zero Extra LLM Bills:** Pure Python 3.10+ stdlib (`json_file` at **1,502 ops/sec** or `sqlite` WAL)—never spawns expensive judge/proposer LLM calls.
- **Drop-In Everywhere:** Works in **Claude Code**, **Antigravity / Gemini CLI**, **OpenCode**, **Hermes**, **Copilot / Codex / Cursor**, and even web chats (**ChatGPT**, **Claude.ai**).
- **Mother Engine Cross-Agent Junctions & Memory Registry:** Install a skill, agent, plugin, or tool once in the canonical hub (`~/.claude/`) and—upon your `[y/N]` confirmation—automatically link it via directory junctions (`mklink /J` / symlinks) across every installed agent on your system, while keeping a compact `<30`-token index in memory for O(1) cross-agent discovery.

Session Pilot Pro Plus combines **offline task-state persistence, repository facts harvesting, and senior-dev prompt discipline** in a single portable package.

## 1. Architectural Model: Mechanism Grading

To maintain absolute transparency, capabilities in Session Pilot Pro Plus are classified by **mechanism**, not marketing claims:

- **● Natively Enforced:** Runs deterministic code in Python stdlib or lifecycle hooks regardless of model compliance.
- **◐ Prompt-Advisory:** Instructs the LLM on behavior/dialect; relies on model adherence.
- **○ Absent / Out of Scope:** Not provided by this package.

| Capability | Status | Mechanism | Details |
|---|:---:|---|---|
| **Task-State Checkpointing (done/next)** | **●** | Python stdlib (JSON / SQLite WAL) | Stores FIFO sliding window of 20 checkpoints with secret scrubbing |
| **Cross-Agent Shared Memory** | **●** | Isolated namespace files / SQLite | Synchronizes variables across subagents and independent sessions |
| **CWE-22 & Secret Sanitization** | **●** | Path hashing + regex redaction | Redacts JWTs, AWS keys, GitHub tokens; prevents directory escapes |
| **Repetition Loop Detection** | **●** | Checkpoint hash cycle detector | Hashes `done` actions; flags 3+ consecutive identical steps with 0 API calls |
| **Repo Facts Auto-Harvesting** | **●** | Post-turn command regex hook | Extracts `build_cmd`, `test_cmd`, `pkg_manager` from terminal executions |
| **Cross-Agent Junction Sync** | **●** | `scripts/junction_engine.py` | Scans installed agents, prompts `[y/N]`, creates junctions from canonical hub |
| **Memory Asset Registry** | **●** | Compact JSON index (`<30` tok/entry) | O(1) skill/plugin/tool lookup across agents without scanning duplicate junctions |
| **Pre-Load Mother Engine Boot** | **●** | `sp.py boot --quiet` / `session_start.py` | Verifies cross-agent junctions & hooks before other skills/tools load |
| **Store Compaction** | **●** | Store checkpoint pruning | Trims checkpoint history array in the store (`sp.py compact`) |
| **Minimal-Diff Discipline (Ponytail)** | **◐** | Prompt instruction | Directs model to output minimal diffs, YAGNI, and transparency notes |
| **Caveman Dense Dialect** | **◐** | Prompt instruction | Strips conversational filler for token savings (inspired by Caveman) |
| **Model Tier Triage (T0..T3)** | **◐** | Advisory heuristic | Recommends appropriate model tier based on task complexity keywords |
| **Pre-Turn Token Budgeting** | **◐** | Character/word heuristic estimate | Pre-turn token estimate (heuristic +-15% or optional tiktoken) |
| **Tool Schema Payload Stripping** | **○** | Harness-dependent | Requires harness proxy/config hooks (e.g. TokenEconomizer deny-list) |

---

## 2. Competitor Context & Peer Baselines

Rather than claiming to replace peer tools with synthetic metrics, Session Pilot Pro Plus defines its clear architectural niche alongside them:

- **[TokenEconomizer](https://github.com/microsoft/TokenEconomizer)**: Excellent for automated log mining and harness-level schema deny-lists (measured 18.4–30.9% input reduction on 277 SWE-bench tasks). Requires Python 3.10+, harness hooks, and auxiliary LLM proposer calls.
- **[Ponytail](https://github.com/DietrichGebert/ponytail)**: Excellent for multi-harness rules configuration enforcing minimal diffs and YAGNI (measured -26% cost, -45% output tokens across 39 tasks).
- **[Caveman](https://github.com/JuliusBrussee/caveman)**: Measured 33.2% input token reduction and 21% cheaper per solved task on Terminal-Bench 4 by stripping filler words.
- **Session Pilot Pro Plus**: Fills the gap for **zero-dependency offline persistence, instant session recall across sessions, zero-billing fact harvesting, and portable single-file skill deployment across both CLI and web-based agents.**

---

## 3. Installation & Setup

### Option A: Pure Skill Mode (Zero Install)
Copy `SKILL.md` into your harness skills directory:
- Claude Code: `~/.claude/skills/session-pilot-pro-plus/SKILL.md`
- Gemini / Antigravity: `~/.gemini/config/skills/session-pilot-pro-plus/SKILL.md`
- OpenCode: `~/.config/opencode/skills/session-pilot-pro-plus/SKILL.md`

### Option B: Mother Engine Auto-Integration (All Installed Agents)
Install once and let the Mother Engine scan your system, prompt `[y/N]` to junction `session-pilot-pro-plus` across all detected agents (Claude Code, Antigravity/Gemini, OpenCode, Hermes, etc.), and configure pre-load boot rules & hooks:
```bash
python hooks/install_hooks.py
```
Pass `--yes` to auto-confirm junction propagation non-interactively.

---

## 4. CLI Quick Reference (`scripts/sp.py`)

```bash
# Session lifecycle
python scripts/sp.py recall [--session <id>]
python scripts/sp.py save --done "implemented auth" --next "write unit tests"
python scripts/sp.py mark-done [--session <id>]
python scripts/sp.py sessions list

# Memory & Facts
python scripts/sp.py fact set build_cmd "pnpm run build"
python scripts/sp.py fact list
python scripts/sp.py memory write --namespace team --key api_url "https://api.internal"
python scripts/sp.py memory read --namespace team --key api_url

# Mother Engine & Cross-Agent Junctions
python scripts/sp.py agents
python scripts/sp.py boot [--fix] [--quiet]
python scripts/sp.py sync <name_or_path> [--kind skill|agent|plugin|tool] [--yes|--no]
python scripts/sp.py sync-all [--kind skill|agent|plugin|tool] [--yes|--no]
python scripts/sp.py registry [list|prune]

# Execution Controls
python scripts/sp.py loop-guard [--threshold 3]
python scripts/sp.py compact [--keep 5]
python scripts/sp.py tier-check "fix race condition in transaction handler"
python scripts/sp.py budget "src/server.ts" --limit 2000
python scripts/sp.py find "react frontend router"
```

---

## 5. Verification & Test Suite

Session Pilot Pro Plus includes two automated test suites with 0 external dependencies:

```bash
# 1. Feature verification suite (46 tests across adapters + Mother Engine)
python scripts/verify.py --adapter json_file
python scripts/verify.py --adapter sqlite

# 2. Concurrency, corruption recovery, and security stress audit (30 scenarios)
python tests/stress_audit.py --adapter json_file
python tests/stress_audit.py --adapter sqlite

# 3. Storage latency & throughput empirical benchmark
python scripts/bench_storage.py --iterations 100

# 4. Modeled 15-turn trajectory & sensitivity analysis
python scripts/eval_ab.py

# 5. Real SWE-bench A/B runner (see SWE_BENCHMARK.md)
python scripts/swebench_ab.py --preset gemini --limit 5 --dry-run

# 6. Interactive REPL for local testing
python scripts/repl.py --adapter json_file
```

---

## 6. Star & Share

If **Session Pilot Pro Plus** saves you tokens, quota, or debugging time:
- **Star the repo** on GitHub so other AI developers can find it.
- **Share the 10-second install** with your team:
  ```bash
  git clone https://github.com/deprofessorie/session-pilot-pro-plus.git ~/.claude/skills/session-pilot-pro-plus
  ```
- **Run the benchmark yourself** on your favorite model with [`SWE_BENCHMARK.md`](SWE_BENCHMARK.md) and open a PR with your results!

---

## 7. License

MIT License © 2026 deProfessori
