#!/usr/bin/env python3
"""
Session Pilot Pro Plus — Session Start Lifecycle Hook
======================================================
Executes automatically when an agent session begins.
Restores prior state and outputs it directly into the context stream.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
SP_PY = ROOT_DIR / "scripts" / "sp.py"


def main():
    # Pre-load Mother Engine check (silent when healthy, minimal tokens)
    try:
        boot_proc = subprocess.run(
            [sys.executable, str(SP_PY), "boot", "--quiet"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if boot_proc.stdout:
            sys.stdout.write(boot_proc.stdout)
    except Exception:
        pass

    session_id = None
    for var in (
        "SESSION_PILOT_ID",
        "CLAUDE_SESSION_ID",
        "ANTIGRAVITY_CONVERSATION_ID",
        "OPENCODE_SESSION_ID",
        "HERMES_SESSION_ID",
        "CODEX_SESSION_ID",
    ):
        val = os.environ.get(var)
        if val and val.strip():
            session_id = val.strip()
            break

    if not session_id and not sys.stdin.isatty():
        try:
            raw = sys.stdin.read().strip()
            if raw:
                payload = json.loads(raw)
                if isinstance(payload, dict) and payload.get("session_id"):
                    session_id = str(payload["session_id"]).strip()
        except Exception:
            pass

    cmd = [sys.executable, str(SP_PY), "recall"]
    if session_id:
        cmd.extend(["--session", session_id])

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.stderr:
            sys.stderr.write(proc.stderr)
        # Lazy-load: refresh compact asset index in background (0ms delay, 0 context tokens)
        try:
            subprocess.run(
                [sys.executable, str(SP_PY), "index", "--bg", "--quiet"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass
        sys.exit(proc.returncode)
    except Exception as e:
        sys.stderr.write(f"[SP Hook Error] Failed to run session_start: {e}\n")
        sys.exit(0)


if __name__ == "__main__":
    main()
