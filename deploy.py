#!/usr/bin/env python3
"""Update loan report from payments.txt, then git push + Render deploy.

Usage (after editing payments.txt):
    cd loan_logs
    python deploy.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_URL = "https://github.com/naveen24-personal/loan.git"
CONFIG_PATH = ROOT / "deploy.config.json"
EXAMPLE_CONFIG = ROOT / "deploy.config.example.json"

TRACKED = [
    "index.html",
    "loan_report.html",
    "generate_report.py",
    "deploy.py",
    "render.yaml",
    ".gitignore",
    "deploy-render.ps1",
    "deploy.config.example.json",
]


def run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    print("+", " ".join(cmd))
    return subprocess.run(
        cmd,
        cwd=ROOT,
        check=check,
        text=True,
        capture_output=False,
    )


def ensure_git_repo() -> None:
    if (ROOT / ".git").exists():
        return
    print("Initializing git repo for loan_logs only...")
    run(["git", "init", "-b", "main"])
    run(["git", "remote", "add", "origin", REPO_URL])


def ensure_remote() -> None:
    result = subprocess.run(
        ["git", "remote", "get-url", "origin"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        run(["git", "remote", "add", "origin", REPO_URL])
        return
    current = (result.stdout or "").strip()
    if current != REPO_URL:
        run(["git", "remote", "set-url", "origin", REPO_URL])


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        if EXAMPLE_CONFIG.exists() and not CONFIG_PATH.exists():
            CONFIG_PATH.write_text(EXAMPLE_CONFIG.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Created {CONFIG_PATH.name} from example — edit RENDER_SITE_URL / RENDER_DEPLOY_HOOK if needed.")
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {CONFIG_PATH}: {exc}") from exc


def trigger_render_hook(hook: str) -> None:
    hook = (hook or "").strip()
    if not hook or "paste" in hook.lower() or "optional" in hook.lower():
        print("No RENDER_DEPLOY_HOOK set — Render will auto-deploy from the GitHub push (if connected).")
        return
    print("Triggering Render deploy hook...")
    req = urllib.request.Request(hook, method="POST", data=b"")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            print(f"Deploy hook OK (HTTP {resp.status})")
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Deploy hook failed: HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"Deploy hook failed: {exc}") from exc


def main() -> int:
    payments = ROOT / "payments.txt"
    if not payments.exists():
        print(f"ERROR: {payments} not found")
        return 1

    print("1) Generating HTML from payments.txt ...")
    run([sys.executable, str(ROOT / "generate_report.py")])
    if not (ROOT / "index.html").exists():
        print("ERROR: index.html was not created")
        return 1

    print("2) Committing changes ...")
    ensure_git_repo()
    ensure_remote()

    existing = [name for name in TRACKED if (ROOT / name).exists()]
    run(["git", "add", *existing])

    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    if status.stdout.strip():
        run(["git", "commit", "-m", "Update loan payment report"])
    else:
        print("No file changes to commit (HTML already up to date).")

    print("3) Pushing to GitHub (Render will rebuild) ...")
    push = subprocess.run(
        ["git", "push", "-u", "origin", "main"],
        cwd=ROOT,
        text=True,
    )
    if push.returncode != 0:
        print("Push failed. Sign in as naveen24-personal, then run again:")
        print("  python deploy.py")
        return push.returncode

    print("4) Render deploy ...")
    config = load_config()
    trigger_render_hook(str(config.get("RENDER_DEPLOY_HOOK", "")))

    site = str(config.get("RENDER_SITE_URL", "")).strip().rstrip("/")
    print()
    print("Done.")
    if site and "your-service" not in site:
        print(f"Live report: {site}")
    else:
        print("If Render is connected to naveen24-personal/loan, it will update in 1-3 minutes.")
        print("Then open your Render URL (index.html is the report).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
