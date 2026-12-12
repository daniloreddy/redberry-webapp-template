"""Install the git hooks that enforce the checks in redberry-webapp-template and redberry-webkit.

    venv/Scripts/python.exe tools/install_hooks.py

Template: pre-commit runs `tools/check_template.py --fast`, pre-push the full check, both with the template venv's
python (a bare `python` in a hook resolves to whatever is on PATH, e.g. the Windows Store alias). The venv must exist;
tools/requirements.txt (copier) is installed into it here, so a rebuilt venv only needs this script rerun.
Webkit: pre-push runs ruff, mypy, pytest. Releasing the webkit never depends on the template: the template pin may lag
(tools/check_template.py and tools/check_versions.py only warn).
Hooks live in .git/hooks (not versioned): rerun after a fresh clone.
"""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent
WEBKIT = TEMPLATE.parent / "redberry-webkit"
MARK = "# managed by redberry-webapp-template/tools/install_hooks.py"
OLD_MARK = "# managed by redberry-webkit-ui/scripts/install_hooks.py"


def write(repo: Path, name: str, body: str) -> bool:
    path = repo / ".git" / "hooks" / name
    if not path.parent.is_dir():
        print(f"skip {repo.name}/{name}: no .git/hooks")
        return False
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="ignore")
        if MARK not in text and OLD_MARK not in text:
            print(f"skip {repo.name}/{name}: foreign hook present")
            return False
    path.write_bytes(f"#!/bin/sh\n{MARK}\n{body}\n".encode())
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"ok   {repo.name}/{name}")
    return True


def remove_old(repo: Path) -> None:
    for name in ("pre-commit", "pre-push"):
        path = repo / ".git" / "hooks" / name
        if path.exists() and OLD_MARK in path.read_text(encoding="utf-8", errors="ignore"):
            path.unlink()
            print(f"removed old {repo.name}/{name}")


def install_tools(venv_python: Path) -> bool:
    if not venv_python.is_file():
        print(f"fail template venv missing: {venv_python} (create it, install requirements.dev.txt, rerun)")
        return False
    requirements = TEMPLATE / "tools" / "requirements.txt"
    result = subprocess.run([str(venv_python), "-m", "pip", "install", "-q", "-r", str(requirements)], check=False)
    if result.returncode != 0:
        print(f"fail pip install -r {requirements.name} into the template venv")
        return False
    print("ok   template venv has tools/requirements.txt")
    return True


def main() -> int:
    py = "venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python"
    venv_python = TEMPLATE / py
    if not install_tools(venv_python):
        return 1
    check = (TEMPLATE / "tools" / "check_template.py").as_posix()
    ok = write(TEMPLATE, "pre-commit", f'exec "{venv_python.as_posix()}" "{check}" --fast')
    ok &= write(TEMPLATE, "pre-push", f'exec "{venv_python.as_posix()}" "{check}"')
    checks = (
        f"{py} -m ruff check . && {py} -m ruff format --check . && {py} -m mypy redberry_webkit && {py} -m pytest -q"
    )
    ok &= write(WEBKIT, "pre-push", f'cd "{WEBKIT.as_posix()}" && {checks}')
    for name in (
        "redberry-webkit-ui",
        "redberry-webkit",
        "redberry-webkit-go",
        "redberry-webkit-j",
        "redberry-webapp-template-go",
        "redberry-webapp-template-j",
    ):
        remove_old(TEMPLATE.parent / name)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
