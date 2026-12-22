"""Fail-fast checks run before `make tag` changes anything.

`make tag` does one irreversible thing: it pushes a tag that every later
release-* target names. This script runs first and refuses to tag unless every
precondition holds, so a dirty tree, a stale checkout or a duplicate version
fails before any commit, tag or push. It reports all problems together.

Publishing is not checked here: `make release-whl` guards the PyPI upload,
which can never be redone for a version, by requiring HEAD to sit on the tag.

Usage: release_preflight.py <new-version>
"""

import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from _version_source import INIT, read_version

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"

# X.Y.Z, with an optional PEP 440 pre/post/dev suffix (e.g. 1.2.0rc1).
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[.-]?(?:a|b|rc|post|dev)\d+)?$")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          cwd=PYPROJECT.parent)


def core(version: str) -> tuple[int, int, int]:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
    return tuple(int(g) for g in m.groups()) if m else (0, 0, 0)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: release_preflight.py <new-version>", file=sys.stderr)
        return 2
    new = sys.argv[1]
    problems: list[str] = []
    warnings: list[str] = []

    if not VERSION_RE.match(new):
        problems.append(f"VERSION '{new}' is not X.Y.Z (optionally rc1/.post1/...)")

    # Strictly ahead of the current one. 0.1.0 after 0.1.0.dev0 is ahead: a
    # development release comes before its final one.
    current = read_version()
    if new == current:
        problems.append(f"VERSION {new} equals the current version in {INIT.name}")
    elif core(new) < core(current):
        problems.append(f"VERSION {new} is older than the current {current}")

    # pyproject.toml still derives the version: a static [project].version
    # would win over __version__ at build time.
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    if "version" in pyproject.get("project", {}):
        problems.append('pyproject.toml has a static [project].version; it must stay '
                        'dynamic = ["version"]')
    elif "version" not in pyproject.get("project", {}).get("dynamic", []):
        problems.append('pyproject.toml no longer declares dynamic = ["version"]')

    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch != "main":
        problems.append(f"on branch '{branch}', not 'main'")

    if git("status", "--porcelain").stdout.strip():
        problems.append("working tree is dirty; commit or stash first")

    if git("tag", "--list", f"v{new}").stdout.strip():
        problems.append(f"tag v{new} already exists")

    git("fetch", "--quiet")
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream.returncode == 0:
        behind = git("rev-list", "--count", "HEAD..@{u}").stdout.strip()
        if behind and behind != "0":
            problems.append(f"local branch is {behind} commit(s) behind "
                            f"{upstream.stdout.strip()}; pull first")

    if shutil.which("gh") is None:
        warnings.append("`gh` not found; install it and run `gh auth login` "
                        "before `make release-github`")
    elif subprocess.run(["gh", "auth", "status"], capture_output=True).returncode != 0:
        warnings.append("`gh` is not authenticated; run `gh auth login` "
                        "before `make release-github`")

    if problems:
        print("Release preflight failed:", file=sys.stderr)
        for p in problems:
            print(f"  x {p}", file=sys.stderr)
        return 1

    for w in warnings:
        print(f"  ! {w}")
    print(f"Preflight OK: {current} -> {new} on {branch}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
