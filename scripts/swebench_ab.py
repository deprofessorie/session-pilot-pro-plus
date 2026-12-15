"""Real A/B SWE-bench runner for Session Pilot Pro Plus.

Runs the same coding-agent tool loop on SWE-bench instances under two conditions:
  - Condition A (baseline): Standard coding-agent prompt without SP++.
  - Condition B (sp_plus):  Same agent augmented with Session Pilot Pro Plus
                            (SKILL.md lean/ponytail discipline + sp.py memory & facts).

Produces:
  - predictions_baseline.jsonl
  - predictions_sp_plus.jsonl
  - ab_metrics.json
  - ab_report.md

Both prediction files follow the official swebench format for evaluation via:
  python -m swebench.harness.run_evaluation --predictions_path ... --modal true
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SP_SCRIPT = SKILL_ROOT / "scripts" / "sp.py"

BASELINE_SYSTEM_PROMPT = """You are an expert software engineer solving a GitHub issue.
You have tools to inspect files, search the repository, run shell/test commands, edit files, and submit your final git diff.
Explore the codebase, reproduce the issue if possible, implement a clean fix, run relevant tests, and call submit_patch when done."""

SP_PLUS_SYSTEM_PROMPT = """Expert SWE-bench engineer (Session Pilot Pro Plus).
Rules:
1. Zero Preamble & CoT Pruning: Emit tool calls with 0 preamble text; before `edit_file`, reason in at most 3 short bullet points.
2. Lean & Surgical: Edit ONLY minimum lines for the root cause. Keep `submit_patch(summary)` under 15 words.
3. No Redundant Reads: Never re-read identical slices or re-run identical searches.
4. Verify & Submit: Run targeted tests, then call `submit_patch`."""

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a shell command inside the repository working directory.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a line range from a file in the repository.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer", "default": 1},
                    "end_line": {"type": "integer", "default": 120},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace an exact target string in a file with replacement text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "target": {"type": "string"},
                    "replacement": {"type": "string"},
                },
                "required": ["path", "target", "replacement"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_text",
            "description": "Search for a regex or substring across files in the repository.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "subpath": {"type": "string", "default": "."},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_patch",
            "description": "Finish the task and submit the current git diff.",
            "parameters": {
                "type": "object",
                "properties": {"summary": {"type": "string"}},
                "required": ["summary"],
            },
        },
    },
]


SP_FACT_TOOL = {
    "type": "function",
    "function": {
        "name": "sp_fact",
        "description": "Store or retrieve durable repository facts (test commands, key file paths) via Session Pilot Pro Plus.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["set", "get", "list"]},
                "key": {"type": "string"},
                "value": {"type": "string"},
            },
            "required": ["action"],
        },
    },
}


def _chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict],
    tools: list[dict],
    temperature: float = 0.0,
) -> dict:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "tools": tools,
        "temperature": temperature,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    for attempt in range(5):
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(2 ** (attempt + 1))
                continue
            raise RuntimeError(f"LLM API HTTP {exc.code}: {body[:500]}") from exc
    raise RuntimeError("LLM API failed after retries")


def _safe_repo_path(repo_dir: Path, rel_path: str) -> Path:
    target = (repo_dir / rel_path).resolve()
    root = repo_dir.resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"Path escapes repository: {rel_path}")
    return target


def _compact_command_output(out: str, limit: int = 2400) -> str:
    """Strip blank/progress noise and keep head + tail traceback within limit."""
    lines = [ln for ln in out.splitlines() if ln.strip() and not ln.strip().startswith(("====", "----"))]
    cleaned = "\n".join(lines)
    if len(cleaned) <= limit:
        return cleaned
    half = limit // 2
    return cleaned[:half] + "\n...[SP++ trimmed middle]...\n" + cleaned[-half:]


def _prune_old_tool_messages(messages: list[dict], keep_recent_turns: int = 2) -> None:
    """
    In-place sliding-window compaction of older tool results (> keep_recent_turns ago)
    so stale file dumps and test logs do not inflate every subsequent turn.
    Preserves exact tool_call_id and a 1-line factual summary.
    """
    tool_indices = [i for i, m in enumerate(messages) if m.get("role") == "tool"]
    if len(tool_indices) <= keep_recent_turns * 2:
        return
    cutoff = len(tool_indices) - (keep_recent_turns * 2)
    for idx in tool_indices[:cutoff]:
        content = str(messages[idx].get("content") or "")
        if len(content) <= 180 or content.startswith("[SP++"):
            continue
        first_line = content.splitlines()[0][:120]
        last_line = content.splitlines()[-1][:80] if "\n" in content else ""
        messages[idx]["content"] = (
            f"[SP++ pruned old output ({len(content)} chars): {first_line}"
            + (f" ... {last_line}]" if last_line else "]")
        )


def _execute_tool(repo_dir: Path, name: str, args: dict, lean: bool = False) -> tuple[str, bool]:
    if name == "run_command":
        cmd = str(args.get("command") or "")
        proc = subprocess.run(
            cmd,
            cwd=str(repo_dir),
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
        )
        out = proc.stdout or ""
        if lean:
            out = _compact_command_output(out, limit=2400)
        elif len(out) > 6000:
            out = out[:3000] + "\n...[truncated]...\n" + out[-3000:]
        return f"exit_code={proc.returncode}\n{out}", False

    if name == "read_file":
        fpath = _safe_repo_path(repo_dir, str(args.get("path") or ""))
        if not fpath.is_file():
            return f"Error: file not found: {args.get('path')}", False
        start = max(1, int(args.get("start_line") or 1))
        max_window = 60 if lean else 120
        req_end = int(args.get("end_line") or (start + max_window))
        end = min(max(start, req_end), start + max_window)
        lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
        sliced = [f"{i}: {lines[i - 1]}" for i in range(start, min(end, len(lines)) + 1)]
        return "\n".join(sliced), False

    if name == "edit_file":
        fpath = _safe_repo_path(repo_dir, str(args.get("path") or ""))
        if not fpath.is_file():
            return f"Error: file not found: {args.get('path')}", False
        content = fpath.read_text(encoding="utf-8", errors="replace")
        target = str(args.get("target") or "")
        replacement = str(args.get("replacement") or "")
        if not target or target not in content:
            return "Error: target text not found in file.", False
        fpath.write_text(content.replace(target, replacement, 1), encoding="utf-8")
        return f"Updated {args.get('path')}", False

    if name == "search_text":
        sub = _safe_repo_path(repo_dir, str(args.get("subpath") or "."))
        pat = re.compile(str(args.get("pattern") or ""), re.IGNORECASE)
        hits: list[str] = []
        max_hits = 20 if lean else 40
        max_line_len = 120 if lean else 160
        files = [sub] if sub.is_file() else sorted(sub.rglob("*"))
        for f in files:
            if not f.is_file() or ".git" in f.parts or f.stat().st_size > 512_000:
                continue
            try:
                for idx, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if pat.search(line):
                        hits.append(f"{f.relative_to(repo_dir)}:{idx}: {line[:max_line_len]}")
                        if len(hits) >= max_hits:
                            return "\n".join(hits), False
            except OSError:
                continue
        return "\n".join(hits) if hits else "No matches.", False

    if name == "submit_patch":
        return "Patch submitted.", True

    return f"Unknown tool: {name}", False


def _run_sp_cmd(args: list[str], env: dict[str, str]) -> str:
    if not SP_SCRIPT.is_file():
        return ""
    proc = subprocess.run(
        [sys.executable, str(SP_SCRIPT), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        timeout=15,
    )
    return (proc.stdout or "").strip()


def _prepare_repo(instance: dict, work_root: Path) -> Path:
    repo_slug = instance["repo"]
    repo_dir = work_root / repo_slug.replace("/", "__")
    if not repo_dir.exists():
        subprocess.run(
            ["git", "clone", "--quiet", f"https://github.com/{repo_slug}.git", str(repo_dir)],
            check=True,
        )
    subprocess.run(["git", "reset", "--hard", "HEAD"], cwd=str(repo_dir), check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "clean", "-fdx"], cwd=str(repo_dir), check=True, stdout=subprocess.DEVNULL)
    subprocess.run(
        ["git", "checkout", "--quiet", instance["base_commit"]],
        cwd=str(repo_dir),
        check=True,
    )
    return repo_dir


def _run_instance_condition(
    instance: dict,
    condition: str,
    repo_dir: Path,
    base_url: str,
    api_key: str,
    model: str,
    max_turns: int,
    dry_run: bool,
) -> dict:
    t0 = time.perf_counter()
    instance_id = instance["instance_id"]
    prompt_tokens = 0
    completion_tokens = 0
    turns = 0

    if dry_run:
        # Synthetic deterministic dry-run to validate pipeline & reporting without API spend
        time.sleep(0.02)
        if condition == "baseline":
            prompt_tokens, completion_tokens, turns = 4200, 650, 6
        else:
            prompt_tokens, completion_tokens, turns = 1850, 210, 4
        return {
            "instance_id": instance_id,
            "condition": condition,
            "model_name_or_path": f"{model}-{condition}",
            "model_patch": f"# dry-run patch for {instance_id} ({condition})\n",
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "turns": turns,
            "elapsed_s": round(time.perf_counter() - t0, 3),
            "status": "dry_run",
        }

    sp_env = os.environ.copy()
    sp_state_dir = tempfile.mkdtemp(prefix=f"sp_{condition}_")
    sp_env["SESSION_PILOT_HOME"] = sp_state_dir
    sp_context = ""
    if condition == "sp_plus":
        sp_context = _run_sp_cmd(["recall", "--session", instance_id], sp_env)

    system_prompt = BASELINE_SYSTEM_PROMPT if condition == "baseline" else SP_PLUS_SYSTEM_PROMPT
    user_prompt = (
        f"Repository: {instance['repo']}\n"
        f"Instance ID: {instance_id}\n"
        f"Issue Description:\n{instance['problem_statement']}\n"
    )
    if sp_context and not sp_context.startswith("NEW SESSION"):
        user_prompt = f"[SP++ Session State]\n{sp_context}\n\n" + user_prompt

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    # Zero extra tool-schema overhead: use identical TOOLS_SCHEMA for both conditions;
    # SP++ harvests facts and checkpoints automatically without burning schema tokens.
    active_tools = TOOLS_SCHEMA
    seen_reads: dict[str, int] = {}
    status = "max_turns"
    try:
        for turn in range(1, max_turns + 1):
            turns = turn
            if condition == "sp_plus":
                _prune_old_tool_messages(messages, keep_recent_turns=2)
            resp = _chat_completion(base_url, api_key, model, messages, active_tools)
            usage = resp.get("usage") or {}
            prompt_tokens += int(usage.get("prompt_tokens") or 0)
            completion_tokens += int(usage.get("completion_tokens") or 0)

            choice = (resp.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            messages.append(msg)

            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                status = "stopped_no_tool"
                break

            done = False
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = fn.get("name", "")
                try:
                    fn_args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    fn_args = {}

                # Loop-guard: avoid re-reading identical file slices in SP++
                read_sig = None
                if condition == "sp_plus" and fn_name == "read_file":
                    read_sig = f"{fn_args.get('path')}:{fn_args.get('start_line', 1)}:{fn_args.get('end_line', 120)}"

                if read_sig and read_sig in seen_reads:
                    result_text = f"[SP++ loop-guard] Already read {read_sig} at turn {seen_reads[read_sig]}."
                    is_done = False
                else:
                    try:
                        result_text, is_done = _execute_tool(
                            repo_dir, fn_name, fn_args, lean=(condition == "sp_plus")
                        )
                        if read_sig:
                            seen_reads[read_sig] = turn
                    except Exception as exc:
                        result_text, is_done = f"Tool error: {exc}", False

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id") or f"call_{turn}_{fn_name}",
                        "content": result_text,
                    }
                )
                if condition == "sp_plus" and fn_name == "run_command":
                    _run_sp_cmd(["harvest", str(fn_args.get("command") or ""), "--project", instance["repo"]], sp_env)
                elif condition == "sp_plus" and fn_name in ("edit_file", "submit_patch"):
                    _run_sp_cmd(
                        ["save", "--session", instance_id, "--done", f"turn {turn}: {fn_name}", "--next", "verify"],
                        sp_env,
                    )
                if is_done:
                    done = True
                    status = "submitted"
            if done:
                break

        diff_proc = subprocess.run(
            ["git", "diff"],
            cwd=str(repo_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        patch = diff_proc.stdout or ""
    finally:
        shutil.rmtree(sp_state_dir, ignore_errors=True)

    return {
        "instance_id": instance_id,
        "condition": condition,
        "model_name_or_path": f"{model}-{condition}",
        "model_patch": patch,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "turns": turns,
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "status": status,
    }


def _load_instances(dataset: str, dataset_file: str | None, offset: int, limit: int) -> list[dict]:
    if dataset_file:
        rows = [json.loads(line) for line in Path(dataset_file).read_text(encoding="utf-8").splitlines() if line.strip()]
        return rows[offset : offset + limit]

    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "Install HuggingFace 'datasets' (`pip install datasets`) or pass --dataset-file path/to/tasks.jsonl"
        ) from exc

    ds = load_dataset(dataset, split="test")
    end = min(len(ds), offset + limit)
    return [dict(ds[i]) for i in range(offset, end)]


def _write_report(out_dir: Path, metrics: list[dict], dataset: str, model: str, in_price: float, out_price: float) -> None:
    base = [m for m in metrics if m["condition"] == "baseline"]
    sp = [m for m in metrics if m["condition"] == "sp_plus"]

    def _agg(rows: list[dict]) -> dict:
        n = max(1, len(rows))
        in_tok = sum(r["prompt_tokens"] for r in rows)
        out_tok = sum(r["completion_tokens"] for r in rows)
        tot_tok = sum(r["total_tokens"] for r in rows)
        turns = sum(r["turns"] for r in rows) / n
        patches = sum(1 for r in rows if r["model_patch"].strip())
        cost = (in_tok / 1e6) * in_price + (out_tok / 1e6) * out_price
        return {
            "count": len(rows),
            "patches_generated": patches,
            "avg_turns": round(turns, 2),
            "prompt_tokens": in_tok,
            "completion_tokens": out_tok,
            "total_tokens": tot_tok,
            "estimated_cost_usd": round(cost, 4),
        }

    agg_a = _agg(base)
    agg_b = _agg(sp)

    def _pct(a: float, b: float) -> str:
        if a == 0:
            return "0.0%"
        return f"{((b - a) / a) * 100:+.1f}%"

    report = "\n".join(
        [
            "# SWE-bench A/B Report: Baseline vs Session Pilot Pro Plus",
            "",
            f"- **Dataset:** `{dataset}`",
            f"- **Model:** `{model}`",
            f"- **Instances:** {agg_a['count']}",
            "",
            "| Metric | Condition A (Baseline) | Condition B (SP++) | Delta |",
            "| :--- | :---: | :---: | :---: |",
            f"| **Patches Generated** | {agg_a['patches_generated']} / {agg_a['count']} | {agg_b['patches_generated']} / {agg_b['count']} | - |",
            f"| **Avg Turns / Task** | {agg_a['avg_turns']} | {agg_b['avg_turns']} | {_pct(agg_a['avg_turns'], agg_b['avg_turns'])} |",
            f"| **Prompt (Input) Tokens** | {agg_a['prompt_tokens']:,} | {agg_b['prompt_tokens']:,} | {_pct(agg_a['prompt_tokens'], agg_b['prompt_tokens'])} |",
            f"| **Completion (Output) Tokens** | {agg_a['completion_tokens']:,} | {agg_b['completion_tokens']:,} | {_pct(agg_a['completion_tokens'], agg_b['completion_tokens'])} |",
            f"| **Total Tokens** | {agg_a['total_tokens']:,} | {agg_b['total_tokens']:,} | {_pct(agg_a['total_tokens'], agg_b['total_tokens'])} |",
            f"| **Est. API Cost (USD)** | ${agg_a['estimated_cost_usd']:.4f} | ${agg_b['estimated_cost_usd']:.4f} | {_pct(agg_a['estimated_cost_usd'], agg_b['estimated_cost_usd'])} |",
            "",
            "## Next Step: Score Resolve Rate",
            "Run official SWE-bench evaluation on both prediction files (via Modal or local Docker):",
            "```bash",
            f"python -m swebench.harness.run_evaluation --dataset_name {dataset} --predictions_path {out_dir / 'predictions_baseline.jsonl'} --max_workers 2 --run_id baseline --modal true",
            f"python -m swebench.harness.run_evaluation --dataset_name {dataset} --predictions_path {out_dir / 'predictions_sp_plus.jsonl'} --max_workers 2 --run_id sp_plus --modal true",
            "```",
        ]
    )
    (out_dir / "ab_report.md").write_text(report + "\n", encoding="utf-8")
    (out_dir / "ab_metrics.json").write_text(
        json.dumps({"baseline": agg_a, "sp_plus": agg_b, "instances": metrics}, indent=2),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="SWE-bench A/B Runner for Session Pilot Pro Plus")
    parser.add_argument("--dataset", default="princeton-nlp/SWE-bench_Lite", help="HuggingFace dataset name")
    parser.add_argument("--dataset-file", default=None, help="Optional local JSONL tasks file")
    parser.add_argument("--offset", type=int, default=0, help="Start index")
    parser.add_argument("--limit", type=int, default=5, help="Number of instances to run")
    parser.add_argument("--preset", choices=["openai", "gemini"], default="openai", help="Provider preset")
    parser.add_argument("--model", default=None, help="Model name for OpenAI-compatible API")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--max-turns", type=int, default=12, help="Max agent turns per instance")
    parser.add_argument("--out-dir", default="results_swebench", help="Output directory")
    parser.add_argument("--in-price", type=float, default=0.15, help="Input $/1M tokens")
    parser.add_argument("--out-price", type=float, default=0.60, help="Output $/1M tokens")
    parser.add_argument("--dry-run", action="store_true", help="Validate pipeline without calling LLM or cloning")
    args = parser.parse_args()

    if args.preset == "gemini":
        args.base_url = args.base_url or "https://generativelanguage.googleapis.com/v1beta/openai/"
        args.model = args.model or "gemini-2.5-flash"
        args.api_key = args.api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    else:
        args.base_url = args.base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        args.model = args.model or "gpt-4o-mini"
        args.api_key = args.api_key or os.environ.get("OPENAI_API_KEY", "")

    if not args.dry_run and not args.api_key:
        print("Error: Set GEMINI_API_KEY / OPENAI_API_KEY or pass --api-key (or use --dry-run).", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    instances = _load_instances(args.dataset, args.dataset_file, args.offset, args.limit)
    print(f"Loaded {len(instances)} instance(s). Running A/B (baseline vs sp_plus)...")

    all_metrics: list[dict] = []
    preds_a: list[dict] = []
    preds_b: list[dict] = []

    work_root = Path(tempfile.mkdtemp(prefix="swebench_ab_repos_"))
    try:
        for idx, inst in enumerate(instances, start=1):
            iid = inst["instance_id"]
            print(f"[{idx}/{len(instances)}] {iid}")
            for cond in ("baseline", "sp_plus"):
                repo_dir = work_root if args.dry_run else _prepare_repo(inst, work_root)
                res = _run_instance_condition(
                    instance=inst,
                    condition=cond,
                    repo_dir=repo_dir,
                    base_url=args.base_url,
                    api_key=args.api_key,
                    model=args.model,
                    max_turns=args.max_turns,
                    dry_run=args.dry_run,
                )
                all_metrics.append(res)
                pred_row = {
                    "instance_id": iid,
                    "model_name_or_path": res["model_name_or_path"],
                    "model_patch": res["model_patch"],
                }
                if cond == "baseline":
                    preds_a.append(pred_row)
                else:
                    preds_b.append(pred_row)
                print(
                    f"  - {cond:<8}: status={res['status']} turns={res['turns']} "
                    f"tokens={res['total_tokens']} ({res['elapsed_s']}s)"
                )
    finally:
        shutil.rmtree(work_root, ignore_errors=True)

    (out_dir / "predictions_baseline.jsonl").write_text(
        "\n".join(json.dumps(r) for r in preds_a) + "\n", encoding="utf-8"
    )
    (out_dir / "predictions_sp_plus.jsonl").write_text(
        "\n".join(json.dumps(r) for r in preds_b) + "\n", encoding="utf-8"
    )
    _write_report(out_dir, all_metrics, args.dataset, args.model, args.in_price, args.out_price)
    print(f"Done! Report written to: {out_dir / 'ab_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
