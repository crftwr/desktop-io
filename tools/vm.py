"""This working tree's tests in a VM, the desktop tests included.

    python3 tools/vm.py <guest> [pytest args...]          # make test-vm GUEST=...

<guest> is an SSH host alias with a table in ~/.config/quality-loop/guests.toml
(qa-win, qa-mac: the images Keyhac and XeFM test in). The run starts the VM
from its clean state, copies this working tree as git sees it onto the share,
installs desktop-io's requirements and its dev extra (pytest, quality-loop)
from PyPI into a fresh venv from the image's Python, and runs pytest there
with --desktop through quality-loop's runner: the tests marked `desktop` take
the foreground, send real input and replace the clipboard, which they skip on
your own machine. Windows runs pytest in the desktop session from a scheduled
task; macOS over SSH. The VM is put away afterwards, and nothing is left in
the image.

The image's free-threaded Python (``free_threaded_python`` in the table) is
used where the table names one, as that is what Keyhac's apps ship; otherwise
its ``python``. The log and the JUnit XML are kept in
temp/vm-test-<guest>-<time>/; the exit code is pytest's.
"""

from __future__ import annotations

import argparse
import datetime
import ntpath
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import tomllib

from quality_loop import guest as ql
from quality_loop.guest import GuestError, suite

ROOT = pathlib.Path(__file__).resolve().parent.parent


def requirements() -> list[str]:
    """What the guest installs: the library's requirements and its dev extra,
    markers and all (pip in the guest leaves out what is for another OS)."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return [*project.get("dependencies", []),
            *project.get("optional-dependencies", {}).get("dev", [])]


def working_tree() -> list[str]:
    """This checkout's files as git sees them: tracked, and untracked but not
    ignored, so .venv, dist and temp stay behind."""
    said = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                          capture_output=True, text=True, check=True)
    return [p for p in said.stdout.split("\0") if p and (ROOT / p).is_file()]


class Guest(ql.Guest):
    """quality-loop's guest, on the image's free-threaded Python."""

    @classmethod
    def for_alias(cls, alias: str) -> "Guest":
        try:
            return cls.from_settings(
                alias, ql.settings_for(alias, os.environ.get("DESKTOP_IO_QA_GUESTS")),
                os.environ.get("DESKTOP_IO_QA_SHARE"))
        except GuestError as error:
            raise SystemExit(f"{alias}: {error}") from None

    @property
    def python(self) -> str:
        return self.settings.get("free_threaded_python") or super().python

    def windowless(self, python: str) -> str:
        """``pythonw3.15t.exe`` beside ``python3.15t.exe``: the free-threaded
        build installs beside a regular one under those names."""
        name = ntpath.basename(python) if self.windows else ""
        if re.fullmatch(r"python3\.\d+t\.exe", name, re.IGNORECASE):
            return python[:-len(name)] + "pythonw" + name[len("python"):]
        return super().windowless(python)

    def test_stage(self) -> pathlib.Path:
        """quality-loop's stage, with this working tree in <stage>/tree."""
        stage = ql.Guest.stage(self, "desktop-io-test-")
        for name in working_tree():
            target = stage / "tree" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        return stage


def run_tests(alias: str, pytest_args: list[str], patience: float) -> int:
    guest = Guest.for_alias(alias)
    # No window, whatever the table says: a window can take a click or a key
    # meant for the host, and the desktop tests drive the guest's own input.
    guest.settings["visible"] = False
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    results = ROOT / "temp" / f"vm-test-{alias}-{stamp}"
    started = time.monotonic()
    code = 3
    with guest.machine():
        stage = guest.test_stage()
        try:
            print(f"vm:      installing the requirements in {alias}...", flush=True)
            python = guest.venv(stage, requirements())
            args = ["--desktop", *(pytest_args or ["tests"])]
            tree = guest.path(stage / "tree")
            environ = {"PYTHONPATH": tree, "PYTHONIOENCODING": "utf-8"}
            print(f"vm:      pytest {' '.join(args)} in {alias}", flush=True)
            code = suite.run_pytest(guest, stage, python, args, cwd=tree, results=results,
                                    environ=environ, path=[tree], patience=patience,
                                    task="desktop-io-test")
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    print(f"vm:      pytest exited {code} in {time.monotonic() - started:.0f}s; "
          f"log and JUnit XML in {results.relative_to(ROOT)}")
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--patience", type=float, default=3600,
                        help="seconds to wait for pytest to end (default 3600)")
    parser.add_argument("guest")
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER,
                        help="for pytest (default: tests)")
    args = parser.parse_args()
    return run_tests(args.guest, args.pytest_args, args.patience)


if __name__ == "__main__":
    sys.exit(main())
