from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

# Files the template owns (rules: "copiare verbatim" / "reference implementation"). A divergence
# here is reported first and reviewed line by line: in a mature project it is often a legitimate
# customization (e.g. app/main.py routes, Docker extras) — never a reason to replace the file.
TEMPLATE_OWNED_FILES = {
    "app/__main__.py",
    "app/main.py",
    "app/core.py",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose-dev.yml",
    ".dockerignore",
    "static/htmx.min.js",
    "scripts/run.bat",
    "scripts/run.sh",
    "scripts/checks.bat",
    "scripts/checks.sh",
    "scripts/set_password.py",
}

# Directories that are never candidates for template alignment: build/venv artifacts,
# runtime data, and per-project working notes (.claude session state, debug dumps, docs
# drafts) that have no counterpart in the template and aren't business logic either.
EXCLUDE_DIRS = {
    ".git",
    "data",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "venv",
    ".venv",
    "node_modules",
    "tools",
    ".claude",
    "debug",
    "docs",
}

# Filenames excluded regardless of directory. ".env" specifically: never inspected per
# project rules (secrets), and it's always project-specific — never a template file.
EXCLUDE_FILENAMES = {".env"}


def _iter_files(root: Path) -> set[str]:
    files: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        rel_dir = Path(dirpath).relative_to(root)
        for name in filenames:
            if name in EXCLUDE_FILENAMES:
                continue
            files.add((rel_dir / name).as_posix())
    return files


def _answers(target: Path, args: argparse.Namespace) -> dict[str, str]:
    """Answers from the target's .copier-answers.yml (all of them: has_api, default_port, ...); CLI flags override."""
    answers: dict[str, str] = {}
    answers_file = target / ".copier-answers.yml"
    if answers_file.is_file():
        raw = yaml.safe_load(answers_file.read_text(encoding="utf-8")) or {}
        for key, value in raw.items():
            if not key.startswith("_"):
                answers[key] = str(value).lower() if isinstance(value, bool) else str(value)
    for key in ("app_name", "app_slug", "github_owner"):
        value = getattr(args, key)
        if value:
            answers[key] = value
    if "app_name" not in answers:
        print("No .copier-answers.yml in the target: pass --app-name", file=sys.stderr)
        sys.exit(1)
    return answers


def _generate_skeleton(dest: Path, answers: dict[str, str]) -> None:
    cmd = [sys.executable, "-m", "copier", "copy", "--trust", "--defaults", "--quiet", "--force"]
    for key, value in answers.items():
        cmd += ["--data", f"{key}={value}"]
    subprocess.run([*cmd, str(TEMPLATE_ROOT), str(dest)], check=True)


def _same(a: Path, b: Path) -> bool:
    return a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def _checklist(title: str, items: list[str], checkbox: bool) -> list[str]:
    lines = [f"\n## {title}\n"]
    if not items:
        lines.append("(nessuno)")
        return lines
    prefix = "- [ ] " if checkbox else "- "
    lines.extend(f"{prefix}`{item}`" for item in items)
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Confronta un progetto esistente con lo skeleton generato dal template, "
        "per allinearlo senza lasciare pezzi divergenti."
    )
    parser.add_argument("target", type=Path, help="Path del progetto esistente da allineare")
    parser.add_argument("--app-name", default=None, help="Override (default: from .copier-answers.yml)")
    parser.add_argument("--app-slug", default=None, help="Override (default: from .copier-answers.yml)")
    parser.add_argument("--github-owner", default=None, help="Override (default: from .copier-answers.yml)")
    parser.add_argument("--report", type=Path, default=None, help="Scrive il report anche su file (markdown)")
    args = parser.parse_args()

    target = args.target.resolve()
    if not target.is_dir():
        print(f"Target not found: {target}", file=sys.stderr)
        sys.exit(1)

    with tempfile.TemporaryDirectory(prefix="align_to_template_") as tmp:
        skeleton = Path(tmp) / "skeleton"
        _generate_skeleton(skeleton, _answers(target, args))

        skeleton_files = _iter_files(skeleton)
        target_files = _iter_files(target)
        common = sorted(skeleton_files & target_files)

        diverging_owned: list[str] = []
        diverging_other: list[str] = []
        identical: list[str] = []
        for rel in common:
            if _same(skeleton / rel, target / rel):
                identical.append(rel)
            elif rel in TEMPLATE_OWNED_FILES:
                diverging_owned.append(rel)
            else:
                diverging_other.append(rel)

        lines = [f"# Report allineamento — {target}\n", f"Skeleton generato da: {TEMPLATE_ROOT}\n"]
        lines += _checklist(
            "1. File owned dal template, DIVERGENTI — rivedere riga per riga, mai sostituire per intero",
            diverging_owned,
            checkbox=True,
        )
        lines += _checklist(
            "2. Files common to both but not owned by the template — divergence expected, check anyway",
            diverging_other,
            checkbox=False,
        )
        lines += _checklist(
            "3. Files ONLY in the target project — business logic to evaluate/port",
            sorted(target_files - skeleton_files),
            checkbox=True,
        )
        lines += _checklist(
            "4. Files ONLY in the skeleton — missing from the target project",
            sorted(skeleton_files - target_files),
            checkbox=True,
        )
        lines.append(f"\n## 5. File identici: {len(identical)}\n")

        report = "\n".join(lines) + "\n"
        print(report)
        if args.report:
            args.report.write_text(report, encoding="utf-8")
            print(f"\nReport scritto in {args.report}")


if __name__ == "__main__":
    main()
