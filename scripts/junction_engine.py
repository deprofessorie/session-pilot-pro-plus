#!/usr/bin/env python3
"""
Session Pilot Pro Plus — Mother Engine: Multi-Agent Junction & Memory Registry
==============================================================================
Scans installed AI agents/harnesses on the system, maintains a single canonical
copy of each skill/agent/plugin/tool, creates directory junctions across all
installed agents (with user consent), and stores a compact (<30 tokens/entry)
index in memory so cross-agent skill discovery uses minimum tokens.
"""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ASSET_KINDS = ("skill", "agent", "plugin", "tool")

KIND_TO_SUBDIR = {
    "skill": "skills",
    "agent": "agents",
    "plugin": "plugins",
    "tool": "scripts",
}

# Known local AI agent / CLI / harness installations relative to user home.
# Each entry maps asset kinds to their relative folder inside the harness root.
AGENT_HARNESSES: List[Dict[str, Any]] = [
    {
        "id": "claude",
        "label": "Claude Code",
        "root": ".claude",
        "subdirs": {
            "skill": "skills",
            "agent": "agents",
            "plugin": "plugins",
            "tool": "scripts",
        },
    },
    {
        "id": "antigravity",
        "label": "Antigravity / Gemini",
        "root": ".gemini/config",
        "subdirs": {
            "skill": "skills",
            "plugin": "plugins",
        },
    },
    {
        "id": "gemini-agents",
        "label": "Gemini Agents",
        "root": ".gemini",
        "subdirs": {
            "agent": "agents",
        },
    },
    {
        "id": "opencode",
        "label": "OpenCode",
        "root": ".config/opencode",
        "subdirs": {
            "skill": "skills",
            "agent": "agents",
        },
    },
    {
        "id": "hermes",
        "label": "Hermes",
        "root": ".hermes",
        "subdirs": {
            "skill": "skills",
            "agent": "agents",
            "plugin": "plugins",
            "tool": "scripts",
        },
    },
    {
        "id": "hermes-agents",
        "label": "Hermes (.agents)",
        "root": ".hermes/.agents",
        "subdirs": {
            "skill": "skills",
            "plugin": "plugins",
        },
    },
    {
        "id": "copilot",
        "label": "GitHub Copilot CLI",
        "root": ".copilot",
        "subdirs": {
            "agent": "agents",
        },
    },
    {
        "id": "codex",
        "label": "Codex CLI",
        "root": ".codex",
        "subdirs": {
            "skill": "skills",
            "agent": "agents",
        },
    },
    {
        "id": "cursor",
        "label": "Cursor",
        "root": ".cursor",
        "subdirs": {
            "skill": "skills",
            "agent": "agents",
        },
    },
    {
        "id": "windsurf",
        "label": "Windsurf",
        "root": ".windsurf",
        "subdirs": {
            "skill": "skills",
        },
    },
    {
        "id": "continue",
        "label": "Continue",
        "root": ".continue",
        "subdirs": {
            "skill": "skills",
        },
    },
    {
        "id": "cline",
        "label": "Cline",
        "root": ".cline",
        "subdirs": {
            "skill": "skills",
        },
    },
    {
        "id": "roo",
        "label": "Roo Code",
        "root": ".roo",
        "subdirs": {
            "skill": "skills",
        },
    },
]


def get_home(home: Optional[Path] = None) -> Path:
    if home is not None:
        return Path(home)
    env_home = os.environ.get("SESSION_PILOT_USER_HOME")
    if env_home:
        return Path(env_home)
    return Path.home()


def get_canonical_root(home: Optional[Path] = None) -> Path:
    """
    Return canonical hub directory where main asset files live.
    Defaults to ~/.claude if present (or creatable), or SESSION_PILOT_CANONICAL_HOME.
    """
    env_canon = os.environ.get("SESSION_PILOT_CANONICAL_HOME")
    if env_canon:
        return Path(env_canon)
    return get_home(home) / ".claude"


def get_canonical_path(name: str, kind: str = "skill", home: Optional[Path] = None) -> Path:
    if kind not in KIND_TO_SUBDIR:
        raise ValueError(f"Unsupported asset kind '{kind}'. Must be one of {ASSET_KINDS}")
    return get_canonical_root(home) / KIND_TO_SUBDIR[kind] / name


def discover_installed_agents(
    home: Optional[Path] = None,
    kind: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Scan user home for installed agent harnesses.
    If `kind` is given, only return harnesses that support that asset kind.
    """
    base = get_home(home)
    found: List[Dict[str, Any]] = []
    for spec in AGENT_HARNESSES:
        root_dir = base / spec["root"]
        if not root_dir.exists() or not root_dir.is_dir():
            continue
        if kind and kind not in spec["subdirs"]:
            continue
        entry = {
            "id": spec["id"],
            "label": spec["label"],
            "root": str(root_dir),
            "subdirs": {
                k: str(root_dir / rel) for k, rel in spec["subdirs"].items()
            },
        }
        found.append(entry)
    return found


def is_reparse_or_symlink(path: Path) -> bool:
    """Detect whether path is a symlink or Windows directory junction."""
    if path.is_symlink():
        return True
    if os.name == "nt" and path.exists():
        try:
            import stat
            st = os.lstat(path)
            if getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                return True
        except OSError:
            pass
    return False


def same_resolved_target(link_path: Path, target_path: Path) -> bool:
    try:
        return os.path.realpath(str(link_path)).lower() == os.path.realpath(str(target_path)).lower()
    except OSError:
        return False


def create_junction(link_path: Path, target_path: Path, force: bool = False) -> str:
    """
    Create a directory junction (Windows) or symlink (POSIX) at `link_path`
    pointing to `target_path`.

    Returns one of:
      - "already_linked"
      - "created"
      - "replaced"
      - "skipped_conflict"
      - "skipped_same_path"
    """
    if os.path.abspath(str(link_path)).lower() == os.path.abspath(str(target_path)).lower():
        return "skipped_same_path"

    if not target_path.exists():
        raise FileNotFoundError(f"Canonical target does not exist: {target_path}")

    if link_path.exists() or is_reparse_or_symlink(link_path):
        if is_reparse_or_symlink(link_path) and same_resolved_target(link_path, target_path):
            return "already_linked"
        if not force:
            return "skipped_conflict"
        # Remove existing junction or directory when forced
        if is_reparse_or_symlink(link_path):
            if os.name == "nt":
                os.rmdir(link_path)
            else:
                link_path.unlink()
        elif link_path.is_dir():
            shutil.rmtree(link_path)
        else:
            link_path.unlink()
        status = "replaced"
    else:
        status = "created"

    link_path.parent.mkdir(parents=True, exist_ok=True)

    if os.name == "nt":
        # mklink /J creates a directory junction without requiring elevation
        proc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(target_path)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise OSError(f"mklink /J failed: {proc.stderr.strip() or proc.stdout.strip()}")
    else:
        os.symlink(target_path, link_path, target_is_directory=True)

    return status


def extract_compact_summary(asset_dir: Path, max_len: int = 120) -> str:
    """
    Extract a minimal-token 1-line summary from SKILL.md, README.md, or *.md.
    """
    candidates = [asset_dir / "SKILL.md", asset_dir / "README.md"]
    if not any(c.exists() for c in candidates):
        candidates.extend(sorted(asset_dir.glob("*.md"))[:1])

    for md in candidates:
        if not md.exists() or not md.is_file():
            continue
        try:
            lines = md.read_text(encoding="utf-8", errors="ignore").splitlines()[:25]
        except OSError:
            continue
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("description:"):
                desc = stripped[len("description:"):].strip().strip('"\'')
                if desc:
                    return desc[:max_len]
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith(("#", "---", "name:", "license:", "metadata:", "version:")):
                return stripped[:max_len]
    return ""


# ─── Compact Memory Registry ──────────────────────────────────────────────

def _registry_path(store=None) -> Path:
    if store is not None and hasattr(store, "index_dir"):
        base = Path(store.index_dir)
    else:
        sp_home = Path(os.environ.get("SESSION_PILOT_HOME", Path.home() / ".session-pilot-pro-plus"))
        base = sp_home / "index"
    base.mkdir(parents=True, exist_ok=True)
    return base / "asset_registry.json"


def load_registry(store=None) -> Dict[str, Any]:
    path = _registry_path(store)
    if not path.exists():
        return {"version": 1, "assets": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("assets"), dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"version": 1, "assets": {}}


def save_registry(reg: Dict[str, Any], store=None) -> None:
    path = _registry_path(store)
    reg["updated_at"] = int(time.time())
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def record_asset_in_memory(
    name: str,
    kind: str,
    canonical_path: Path,
    agents: List[str],
    summary: Optional[str] = None,
    store=None,
) -> Dict[str, Any]:
    """
    Persist a compact (<30 tokens) asset record so any agent can resolve
    skills/plugins/tools in O(1) without scanning duplicate junctions.
    """
    reg = load_registry(store)
    key = f"{kind}:{name}"
    compact_summary = summary if summary is not None else extract_compact_summary(canonical_path)
    entry = {
        "name": name,
        "kind": kind,
        "canonical": str(canonical_path),
        "summary": compact_summary,
        "agents": sorted(set(agents)),
        "updated_at": int(time.time()),
    }
    reg["assets"][key] = entry
    save_registry(reg, store)
    return entry


def query_asset_memory(keywords: str, store=None, limit: int = 5) -> List[Tuple[int, int, Dict[str, Any]]]:
    """
    Search the compact memory registry first to minimize token consumption.
    Returns list of (score, coverage_pct, entry).
    """
    reg = load_registry(store)
    terms = [w.lower() for w in keywords.split() if w.strip()]
    if not terms:
        return []

    scored: List[Tuple[int, int, Dict[str, Any]]] = []
    for entry in reg.get("assets", {}).values():
        name = entry.get("name", "").lower()
        summary = entry.get("summary", "").lower()
        kind = entry.get("kind", "").lower()
        combined = f"{name} {kind} {summary}"
        score = sum(3 if t == name else (1 if t in combined else 0) for t in terms)
        if score > 0:
            cov = int((sum(1 for t in terms if t in combined) / len(terms)) * 100)
            scored.append((score, cov, entry))

    scored.sort(key=lambda x: (-x[0], -x[1], x[2].get("name", "")))
    return scored[:limit]


def prune_registry(store=None) -> int:
    """Remove entries whose canonical path no longer exists."""
    reg = load_registry(store)
    assets = reg.get("assets", {})
    stale = [k for k, v in assets.items() if not Path(v.get("canonical", "")).exists()]
    for k in stale:
        del assets[k]
    if stale:
        save_registry(reg, store)
    return len(stale)


def rebuild_asset_index(home: Optional[Path] = None, store=None) -> Dict[str, Any]:
    """
    Scan all installed agents' skill/agent/plugin/tool directories, deduplicate
    by resolved canonical realpath, and atomically refresh the compact memory
    index so on-demand `SP find` resolves in O(1) without loading everything
    into session context at startup.
    """
    agents = discover_installed_agents(home=home)
    by_realpath: Dict[str, Dict[str, Any]] = {}

    for ag in agents:
        ag_id = ag["id"]
        for kind, subdir_str in ag["subdirs"].items():
            base = Path(subdir_str)
            if not base.exists() or not base.is_dir():
                continue
            for item in base.iterdir():
                if not item.is_dir() or item.name.startswith("."):
                    continue
                try:
                    real = os.path.realpath(str(item)).lower()
                except OSError:
                    continue
                if real not in by_realpath:
                    by_realpath[real] = {
                        "name": item.name,
                        "kind": kind,
                        "canonical": os.path.realpath(str(item)),
                        "summary": extract_compact_summary(item),
                        "agents": [ag_id],
                        "updated_at": int(time.time()),
                    }
                else:
                    if ag_id not in by_realpath[real]["agents"]:
                        by_realpath[real]["agents"].append(ag_id)

    reg = {"version": 1, "assets": {}}
    for entry in by_realpath.values():
        entry["agents"] = sorted(set(entry["agents"]))
        reg["assets"][f"{entry['kind']}:{entry['name']}"] = entry

    save_registry(reg, store)
    return {"indexed": len(reg["assets"]), "agents": len(agents)}


# ─── Propagation & User Choice Prompt ─────────────────────────────────────

def prompt_propagate(
    name: str,
    kind: str,
    agent_labels: List[str],
    yes: Optional[bool] = None,
) -> bool:
    """
    Ask the user whether to propagate the installed skill/agent/plugin/tool
    to all detected agents on the system via junctions.
    """
    if yes is True:
        return True
    if yes is False:
        return False
    if not sys.stdin.isatty():
        return False

    targets = ", ".join(agent_labels) if agent_labels else "none"
    try:
        ans = input(
            f"Install/link '{name}' ({kind}) via junctions for all {len(agent_labels)} "
            f"detected agents [{targets}]? [y/N]: "
        ).strip().lower()
        return ans in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False


def sync_asset(
    source_or_name: str,
    kind: str = "skill",
    home: Optional[Path] = None,
    yes: Optional[bool] = None,
    force: bool = False,
    dry_run: bool = False,
    store=None,
) -> Dict[str, Any]:
    """
    Ensure `source_or_name` lives in the canonical hub, prompt user to propagate
    junctions to all installed agents, create junctions, and record in memory.
    """
    if kind not in ASSET_KINDS:
        raise ValueError(f"Unsupported kind '{kind}'. Choose from {ASSET_KINDS}")

    src_candidate = Path(source_or_name)
    if src_candidate.exists() and src_candidate.is_dir():
        name = src_candidate.name
        canonical = get_canonical_path(name, kind=kind, home=home)
        if not same_resolved_target(src_candidate, canonical) and (not canonical.exists() or force):
            if not dry_run:
                canonical.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(
                    src_candidate,
                    canonical,
                    dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
                )
    else:
        name = source_or_name
        canonical = get_canonical_path(name, kind=kind, home=home)
        # Check if installed in any non-canonical agent directory
        if not canonical.exists():
            for ag in discover_installed_agents(home=home, kind=kind):
                cand = Path(ag["subdirs"][kind]) / name
                if cand.exists() and cand.is_dir() and not is_reparse_or_symlink(cand):
                    if not dry_run:
                        canonical.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(cand), str(canonical))
                    break

    if not canonical.exists() and not dry_run:
        raise FileNotFoundError(
            f"Asset '{name}' ({kind}) not found at canonical path {canonical} or any installed agent."
        )

    agents = discover_installed_agents(home=home, kind=kind)
    target_agents = [
        ag for ag in agents
        if Path(ag["subdirs"][kind]) / name != canonical
    ]

    approved = prompt_propagate(
        name,
        kind,
        [ag["id"] for ag in target_agents],
        yes=yes,
    )

    results: Dict[str, str] = {}
    linked_agent_ids: List[str] = []

    # Record canonical owner if present
    for ag in agents:
        if Path(ag["subdirs"][kind]) / name == canonical:
            linked_agent_ids.append(ag["id"])

    if approved:
        for ag in target_agents:
            link_path = Path(ag["subdirs"][kind]) / name
            if dry_run:
                results[ag["id"]] = f"would_link -> {link_path}"
                linked_agent_ids.append(ag["id"])
            else:
                status = create_junction(link_path, canonical, force=force)
                results[ag["id"]] = status
                if status in ("created", "replaced", "already_linked"):
                    linked_agent_ids.append(ag["id"])
    else:
        for ag in target_agents:
            results[ag["id"]] = "declined_by_user"

    if not dry_run and canonical.exists():
        record_asset_in_memory(
            name=name,
            kind=kind,
            canonical_path=canonical,
            agents=linked_agent_ids,
            store=store,
        )

    return {
        "name": name,
        "kind": kind,
        "canonical": str(canonical),
        "approved": approved,
        "results": results,
        "linked_agents": linked_agent_ids,
    }


def verify_mother_engine(
    home: Optional[Path] = None,
    auto_fix: bool = False,
    yes: Optional[bool] = None,
    store=None,
) -> Dict[str, Any]:
    """
    Pre-load verification for Session Pilot Pro Plus (Mother Engine).
    Runs before other skills/tools are loaded to verify:
      1. Canonical mother engine exists.
      2. All detected agents with a skill directory have a junction to it.
      3. Memory registry has the mother engine recorded.
    """
    skill_name = "session-pilot-pro-plus"
    canonical = get_canonical_path(skill_name, kind="skill", home=home)
    canonical_ok = (canonical / "SKILL.md").exists() and (canonical / "scripts" / "sp.py").exists()

    agents = discover_installed_agents(home=home, kind="skill")
    missing: List[str] = []
    linked: List[str] = []
    conflicts: List[str] = []

    for ag in agents:
        link_path = Path(ag["subdirs"]["skill"]) / skill_name
        if os.path.abspath(str(link_path)).lower() == os.path.abspath(str(canonical)).lower():
            if canonical_ok:
                linked.append(ag["id"])
            continue
        if is_reparse_or_symlink(link_path) and same_resolved_target(link_path, canonical):
            linked.append(ag["id"])
        elif link_path.exists():
            conflicts.append(ag["id"])
        else:
            missing.append(ag["id"])

    if auto_fix and canonical_ok and (missing or conflicts):
        sync_res = sync_asset(
            skill_name,
            kind="skill",
            home=home,
            yes=yes,
            force=bool(conflicts),
            store=store,
        )
        linked = sync_res["linked_agents"]
        missing = [ag["id"] for ag in agents if ag["id"] not in linked]
        conflicts = []

    reg = load_registry(store)
    in_memory = f"skill:{skill_name}" in reg.get("assets", {})
    if canonical_ok and not in_memory:
        record_asset_in_memory(
            name=skill_name,
            kind="skill",
            canonical_path=canonical,
            agents=linked,
            store=store,
        )
        in_memory = True

    healthy = canonical_ok and not missing and not conflicts and in_memory
    return {
        "healthy": healthy,
        "canonical": str(canonical),
        "canonical_ok": canonical_ok,
        "detected_agents": [ag["id"] for ag in agents],
        "linked": linked,
        "missing": missing,
        "conflicts": conflicts,
        "in_memory": in_memory,
    }
