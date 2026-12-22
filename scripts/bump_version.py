"""Rewrite the `__version__ = "..."` literal in desktop_io/__init__.py.

Used by `make tag VERSION=x.y.z`. That literal is the single source of truth
for the version (see scripts/_version_source.py). Prints `old -> new` so the
release recipe echoes what changed.
"""

import sys

from _version_source import write_version


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: bump_version.py <new-version>", file=sys.stderr)
        return 2
    new = sys.argv[1]
    old = write_version(new)
    print(f"{old} -> {new}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
