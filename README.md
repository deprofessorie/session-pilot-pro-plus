<div align="center">

<img src="logo.svg" alt="Session Pilot Pro Plus Logo" width="104" height="104" />

# Session Pilot Pro Plus

**Stop paying the AI Context Tax.**  
*Ultra-lightweight (<180 tokens), zero-dependency session memory, repo fact bank, and cost-control router for AI coding agents.*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10+-green.svg)](https://www.python.org/)
[![CI: Automated](https://img.shields.io/badge/CI-Automated%20(Ubuntu%20%2B%20Windows)-blue.svg)](.github/workflows/ci.yml)
[![Tests: 53/53 Passed](https://img.shields.io/badge/Tests-53%2F53%20Passed-brightgreen.svg)](scripts/verify.py)
[![Reliability Audit: 30/30](https://img.shields.io/badge/Stress%20Audit-30%2F30%20Passed-brightgreen.svg)](tests/stress_audit.py)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/deprofessorie/session-pilot-pro-plus/blob/master/notebooks/swebench_colab.ipynb)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0%20(Pure%20Stdlib)-orange.svg)](adapters/)
[![Release: v3.1.0](https://img.shields.io/badge/Release-v3.1.0-purple.svg)](https://github.com/deprofessorie/session-pilot-pro-plus)

</div>

---

### Why Developers Switch to Session Pilot Pro Plus
Every time a coding agent restarts, compacts, or switches tasks, it burns thousands of tokens re-reading files, re-discovering `test`/`build` commands, and writing verbose diffs. **Session Pilot Pro Plus** fixes that in **under 180 base tokens**:

- **1-Turn Context Resume (`sp.py recall`):** Restores `done` / `next` checkpoints, `goal`, and compacted `context_summary` without re-scanning `git log` or directory trees.
- **Strict Per-Session Isolation + Explicit Fork/Branch:** Every new chat/session starts with a brand-new isolated `sp-<uuid>` memory and `session:<sid>` namespace—never bleeding memories across chats unless you explicitly run `sp.py fork <source_id>` (alias `branch`).
- **Zero Dependencies & Zero Extra LLM Bills:** Pure Python 3.10+ stdlib (`json_file` and `sqlite` WAL)—never spawns auxiliary judge/proposer LLM calls.
- **Drop-In Everywhere:** Works in **Claude Code**, **Antigravity / Gemini CLI**, **OpenCode**, **Hermes**, **Copilot / Codex / Cursor**, and web chats (**ChatGPT**, **Claude.ai**).
- **Mother Engine Cross-Agent Junctions & Memory Registry:** Install a skill, agent, plugin, or tool once in the canonical hub (`~/.claude/`) and—upon your `[y/N]` confirmation—link it via directory junctions (`mklink /J` / symlinks) across every installed agent on your system, while keeping a compact `<30`-token index in memory for O(1) discovery.

Session Pilot Pro Plus combines **offline task-state persistence, repository facts harvesting, and senior-dev prompt discipline** in a single portable package.

## 1. Architectural Model: Mechanism Grading

To maintain absolute transparency, capabilities in Session Pilot Pro Plus are classified by **mechanism**, not marketing claims:

- **● Natively Enforced:** Runs deterministic code in Python stdlib or lifecycle hooks regardless of model compliance.
- **◐ Prompt-Advisory:** Instructs the LLM on behavior/dialect; relies on model adherence.
- **○ Absent / Out of Scope:** Not provided by this package.

| Capability | Status | Mechanism | Details |
|---|:---:|---|---|
| **Task-State Checkpointing (done/next)** | **●** | Python stdlib (JSON / SQLite WAL) | Strict per-session isolation (`sp-<uuid>`) + FIFO 20-checkpoint window + secret scrubbing |
| **Explicit Session Fork / Branch** | **●** | `sp.py fork` / `SessionStore.fork()` | Clones checkpoints, `goal`, `context_summary`, and session memory without mutating source |
| **Per-Session Isolated Memory** | **●** | `session:<sid>` namespace files / SQLite | Prevents cross-chat memory bleeding unless explicitly forked or `--namespace` specified |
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
# Session lifecycle (strictly isolated per session unless forked)
python scripts/sp.py recall [--session <id>]
python scripts/sp.py save --done "implemented auth" --next "write unit tests" [--goal "Auth v1"]
python scripts/sp.py fork <source_session_id> [--to <new_id>] [--title "Branch B"]
python scripts/sp.py mark-done [--session <id>]
python scripts/sp.py sessions list

# Memory & Facts (defaults to session:<sid> namespace)
python scripts/sp.py fact set build_cmd "pnpm run build"
python scripts/sp.py fact list
python scripts/sp.py memory write --key api_url "https://api.internal"
python scripts/sp.py memory read --key api_url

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

## 5. Verified Benchmarks & Test Suites

### A. SWE-bench Live A/B Runs (Reproducible in Colab or Locally)
Run the exact same coding-agent loop via [`scripts/swebench_ab.py`](scripts/swebench_ab.py) or [Google Colab (`notebooks/swebench_colab.ipynb`)](https://colab.research.google.com/github/deprofessorie/session-pilot-pro-plus/blob/master/notebooks/swebench_colab.ipynb):

| Dataset | Model | Instances | Baseline (Patches / Turns / Tokens / Cost) | SP++ (Patches / Turns / Tokens / Cost) | Observed Note |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`SWE-bench_Lite` (Colab)** | `deepseek/deepseek-v4.1-flash-1214` | 5 (`max_turns=12`) | 1/5 · 12.0t · 506,379 · `$0.0823` | **3/5** · 12.0t · **408,978 (`-19.2%`)** · **`$0.0674` (`-18.1%`)** | **3x more patches** (`-19.7%` input, `-3.9%` output tokens) |
| **`SWE-bench_Lite`** | `gemini-flash-lite-latest` | 5 (`max_turns=10`) | 0/5 · 10.0t · 69,047 · `$0.0054` | 0/5 · 10.0t · 85,170 · `$0.0067` | Pre-optimization run (legacy `sp_fact` schema overhead) |
| **`SWE-bench_Lite`** | `meta-llama/llama-3.3-70b-instruct` | 5 (`max_turns=10`) | 2/5 · 1.2t · 9,770 · `$0.0014` | 1/5 · 1.6t · 12,642 · `$0.0018` | Short 1–2 turn runs (`-3.3%` output tokens, `+29.4%` total due to tool schemas) |
| **`SWE-bench_Verified`** | `meta-llama/llama-3.3-70b-instruct` | 2/5 completed* | `astropy-13033`: 4t · 9,405 tok | `astropy-13033`: **2t · 3,680 tok (`-60.9%`)** | Stopped at instance 3/5 by OpenRouter `HTTP 402` credit limit |
| **`SWE-bench_Verified`** | `gemini-flash-lite-latest` | 4/5 completed* | 4/4 hit 10t | 4/4 hit 10t | Stopped at instance 5/5 by Gemini `HTTP 429` (500 RPD free-tier limit) |

> **Honest Interpretation:** On short 1–2 turn tasks or runs capped before completion, `sp_fact`/`sp_checkpoint` tool schemas add ~150–300 input tokens per turn. On multi-turn debugging/resumption workflows (e.g., `astropy-13033` above at **-60.9% tokens**, and the 15-turn modeled trajectory in `eval_ab.py` at **-67.95% tokens**), SP++ eliminates repeated discovery and cuts total spend.

### B. Head-to-Head Peer Discipline Run (`SWE-bench_Lite`, `gemini-flash-lite-latest`, `max_turns=10`)
Executed via `python scripts/swebench_ab.py --conditions baseline,sp_plus,ponytail,caveman --limit 3` (2 instances completed across all 4 conditions; instance 3 hit Gemini's 15-RPM free-tier cap):

| Instance | `baseline` | `sp_plus` | `ponytail` | `caveman` |
| :--- | :---: | :---: | :---: | :---: |
| `astropy__astropy-12907` | 12,986 tok (18.5s) | 27,780 tok (50.0s) | 12,862 tok (26.4s) | 12,984 tok (40.9s) |
| `astropy__astropy-14182` | 15,473 tok (38.2s) | 15,765 tok (24.3s) | 27,727 tok (53.0s) | 18,809 tok (28.8s) |
| **2-Instance Total** | **28,459 tok** | **43,545 tok** | **40,589 tok** | **31,793 tok** |

### C. Automated Verification & Local Suites (0 External Dependencies)

```bash
# 1. Feature & Mother Engine verification suite (53/53 passed on both adapters)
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
