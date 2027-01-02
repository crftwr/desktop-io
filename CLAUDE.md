# desktop-io

Reading and driving the desktop from Python, on macOS and Windows: the platform
hooks, the element tree, waits, clicks, field writes, key output and `Runtime`.
It was Keyhac's `desktop_io/` until it became a repository of its own; Keyhac
(`../keyhac`) and ExoHands (`../exohands`) are built on it.

## Rules

- **It never imports `keyhac`, `puikit` or `exohands`**, inside functions
  included. `tests/test_runtime.py` checks it, and runs the library with
  `keyhac` absent. What it needs from an application it is told
  (`desktop_io.log.set_root`, `api_marks.own_package`,
  `capture.excluded_loggers`).
- **Every change is additive.** Keyhac shows this library's classes as its own
  public API (`InputContext`, `keymap.ui`, the platform interfaces), and pins a
  `desktop-io>=` floor. A rename keeps the old name working; new API that may
  still change carries `@preview` (`desktop_io/api_marks.py`); a callback never
  gains an argument. A platform-optional feature is a capability flag that
  defaults off (`InputHook.can_hold`).
- Outside `desktop_io/platform/`, no OS modules (`ctypes.windll`, `AppKit`,
  `Quartz`, Win32 constants): all OS access goes through the interfaces in
  `desktop_io/platform/base.py`.
- Windows ctypes: every prototype (`argtypes`/`restype`) is declared explicitly.
- A constant another program relies on (`AS_IS_MARK`) never changes once
  released.
- Always on a feature branch with a pull request; never commit to main, except
  `make tag`'s release commit.
- Commit messages and issue references: a bare `#N` is this repository's. The
  history before the split says `crftwr/keyhac#N`, and so should a new mention
  of a Keyhac issue.

## Before changing code: check for other sessions, use a worktree

Several sessions may work on this repository at once. Before the first change of
a session, check that no other session is already changing the same checkout:

```
git status -sb       # changes you did not make, or a branch for other work
git worktree list    # worktrees already in use, and their branches
```

- **If the checkout has changes you did not make, or is on a branch for other
  work, make a worktree** and do all of your work there. Do not stash, commit,
  discard or switch away from what another session left.
- **If it is clean and on `main`**, a feature branch in place is fine.
- A worktree goes beside the checkout, as `../desktop-io-{worktree-name}`:

  ```
  git fetch origin
  git worktree add --no-track -b {branch} ../desktop-io-{worktree-name} origin/main
  ```

**The same goes for any neighbouring repository** the work also changes
(ExoHands, PuiKit): check its checkout in the same way, and put its worktree at
`../{repository}-{worktree-name}`.

A new worktree has no `.venv` (it is gitignored); `make venv` or `make test` there
makes one. Do not use the main checkout's: it is installed from the main
checkout's code.

## Tests

`make test` runs the suite on fakes. Tests that take the foreground, send real
keys or replace the clipboard are marked `desktop` and run only with
`--desktop`, in a VM, never on your own desktop. Before a release, run them in
both the macOS and the Windows VM.

## Releasing

`make tag VERSION=x.y.z`, then `make release-github`, then `make release-whl`;
`make release-status` shows what has landed. The version's one source is
`desktop_io/__init__.py`'s `__version__`. Write the release note by hand
(`gh release edit`), for people building on the library. After a release,
raise the `desktop-io>=` floor in Keyhac and ExoHands when they need it.
