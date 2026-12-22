# desktop-io

Read and drive the desktop from Python, on macOS and Windows: the windows on
the screen, the accessibility tree of their controls, clicks, keys and field
writes on it, waits, and a low-level keyboard and mouse hook.

It began as the part of [Keyhac](https://github.com/crftwr/keyhac) that does
this, and is now a library of its own, used by Keyhac and
[Yorozu](https://github.com/crftwr/yorozu). It knows nothing of either.

**Not released yet.** The history here comes from Keyhac's: a number such as
`crftwr/keyhac#387` in a commit message is a Keyhac pull request.

## Development

```
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -q
```

On Windows, `.venv\Scripts\python.exe` instead. Tests that take the
foreground, send real keys or replace the clipboard are marked `desktop` and
run only with `--desktop`, which is for a virtual machine, not your own
desktop.

MIT License.
