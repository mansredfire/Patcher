#!/usr/bin/env python3
"""
Patcher — Versioned Code Patch Manager

Drop this into any project root. Put patch files in patches/.
Each patch is a Python module that knows how to apply itself.

Usage:
    python patcher.py status          # Show applied/pending patches
    python patcher.py apply 1         # Apply patch 1
    python patcher.py apply all       # Apply all pending patches in order
    python patcher.py rollback 1      # Rollback patch 1 (git revert)
    python patcher.py preview 1       # Show what patch 1 will do
"""

import sys
import os
import json
import subprocess
import importlib.util
from pathlib import Path
from datetime import datetime

# ── Config ──────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).parent
PATCHES_DIR = PROJECT_ROOT / "patches"
PATCH_LOG = PROJECT_ROOT / "data" / "patch_log.json"


# ── Patch Discovery ─────────────────────────────────────────────────

def discover_patches():
    """Find all patch_XX_*.py modules in patches/, sorted by number."""
    patches = []
    for f in sorted(PATCHES_DIR.glob("patch_*.py")):
        name = f.stem
        parts = name.split("_", 2)
        if len(parts) >= 2 and parts[1].isdigit():
            num = int(parts[1])
            spec = importlib.util.spec_from_file_location(name, f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            patches.append({
                "number": num,
                "name": name,
                "path": str(f),
                "title": getattr(mod, "TITLE", name),
                "description": getattr(mod, "DESCRIPTION", ""),
                "files_modified": getattr(mod, "FILES_MODIFIED", []),
                "depends_on": getattr(mod, "DEPENDS_ON", []),
                "module": mod,
            })
    return patches


def load_log():
    if PATCH_LOG.exists():
        with open(PATCH_LOG, "r") as f:
            return json.load(f)
    return {"applied": [], "history": []}


def save_log(log):
    PATCH_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(PATCH_LOG, "w") as f:
        json.dump(log, f, indent=2)


# ── Git Helpers ─────────────────────────────────────────────────────

def git(*args):
    result = subprocess.run(
        ["git"] + list(args),
        cwd=str(PROJECT_ROOT),
        capture_output=True, text=True
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def git_is_repo():
    code, _, _ = git("rev-parse", "--is-inside-work-tree")
    return code == 0


def git_init_if_needed():
    if not git_is_repo():
        print("  Initializing git repo...")
        git("init")
        git("add", ".")
        git("commit", "-m", "Initial commit — before patches")
        print("  ✓ Git repo initialized")


def git_has_changes():
    code, out, _ = git("status", "--porcelain")
    return bool(out)


def git_current_branch():
    _, out, _ = git("branch", "--show-current")
    return out or "master"


# ── Commands ────────────────────────────────────────────────────────

def cmd_status():
    patches = discover_patches()
    log = load_log()
    applied = set(log["applied"])

    print("\n╭──────────────────────────────╮")
    print("│  Patcher — Patch Status      │")
    print("╰──────────────────────────────╯\n")

    if not patches:
        print("  No patches found in patches/\n")
        return

    for p in patches:
        status = "✅ Applied" if p["number"] in applied else "⏳ Pending"
        print(f"  Patch {p['number']:02d}: {p['title']}")
        print(f"           {status}")
        if p["description"]:
            print(f"           {p['description'][:80]}")
        if p["depends_on"]:
            print(f"           Requires: {p['depends_on']}")
        print()

    print(f"  {len(applied)}/{len(patches)} patches applied.\n")


def cmd_preview(patch_num):
    patches = discover_patches()
    patch = next((p for p in patches if p["number"] == patch_num), None)

    if not patch:
        print(f"  ✗ Patch {patch_num} not found.")
        return

    print(f"\n  Patch {patch_num:02d}: {patch['title']}")
    print(f"  {'─' * 50}")
    if patch["description"]:
        print(f"  {patch['description']}")
    print(f"\n  Files that will be modified:")
    for f in patch["files_modified"]:
        print(f"    • {f}")
    if hasattr(patch["module"], "preview"):
        print(f"\n  Changes:")
        patch["module"].preview(PROJECT_ROOT)
    print()


def cmd_apply(target):
    patches = discover_patches()
    log = load_log()
    applied = set(log["applied"])

    git_init_if_needed()

    if target == "all":
        to_apply = [p for p in patches if p["number"] not in applied]
    else:
        num = int(target)
        to_apply = [p for p in patches if p["number"] == num]
        if to_apply and to_apply[0]["number"] in applied:
            print(f"  ✗ Patch {num} already applied.")
            return

    if not to_apply:
        print("  Nothing to apply.")
        return

    if git_has_changes():
        print("  ⚠ Uncommitted changes. Commit or stash first.")
        print("    git add . && git commit -m 'save work'")
        return

    for patch in to_apply:
        num = patch["number"]
        branch = f"patch/{patch['name']}"

        print(f"\n  Applying Patch {num:02d}: {patch['title']}")
        print(f"  {'─' * 50}")

        # Check dependencies
        for dep in patch["depends_on"]:
            if dep not in applied:
                print(f"  ✗ Requires Patch {dep:02d} first.")
                return

        main = git_current_branch()
        git("checkout", "-b", branch)

        try:
            patch["module"].apply(PROJECT_ROOT)
            print(f"  ✓ Code changes applied")

            git("add", ".")
            git("commit", "-m", f"Patch {num:02d}: {patch['title']}")
            print(f"  ✓ Committed to branch: {branch}")

            git("checkout", main)
            git("merge", branch, "--no-ff", "-m",
                f"Merge patch {num:02d}: {patch['title']}")
            print(f"  ✓ Merged to {main}")

            log["applied"].append(num)
            log["history"].append({
                "patch": num,
                "name": patch["name"],
                "title": patch["title"],
                "applied_at": datetime.now().isoformat(),
                "branch": branch,
            })
            save_log(log)
            applied.add(num)

            print(f"  ✅ Patch {num:02d} applied!")

        except Exception as e:
            print(f"  ✗ Failed: {e}")
            git("checkout", main)
            git("branch", "-D", branch)
            print(f"  ↩ Rolled back to {main}")
            return


def cmd_rollback(patch_num):
    log = load_log()

    if patch_num not in log["applied"]:
        print(f"  ✗ Patch {patch_num} is not applied.")
        return

    _, git_log, _ = git("log", "--oneline", "--all",
                        f"--grep=Merge patch {patch_num:02d}")
    if not git_log:
        print(f"  ✗ Could not find merge commit for patch {patch_num}.")
        return

    commit = git_log.split()[0]
    print(f"\n  Rolling back Patch {patch_num:02d}...")

    code, _, err = git("revert", commit, "-m", "1", "--no-edit")
    if code == 0:
        log["applied"].remove(patch_num)
        log["history"].append({
            "patch": patch_num,
            "action": "rollback",
            "rolled_back_at": datetime.now().isoformat(),
        })
        save_log(log)
        print(f"  ✅ Patch {patch_num:02d} rolled back.")
    else:
        print(f"  ✗ Failed: {err}")


# ── Main ────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return

    cmd = sys.argv[1].lower()

    if cmd == "status":
        cmd_status()
    elif cmd == "preview" and len(sys.argv) >= 3:
        cmd_preview(int(sys.argv[2]))
    elif cmd == "apply" and len(sys.argv) >= 3:
        cmd_apply(sys.argv[2])
    elif cmd == "rollback" and len(sys.argv) >= 3:
        cmd_rollback(int(sys.argv[2]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
