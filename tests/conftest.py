import os
import shutil
import sys
import tempfile

import pytest


# --- an empty home for the whole run ----------------------------------------
#
# A test that forgets to pass its own path would read the runner's home, and
# pass or fail with what that machine holds. Set in pytest_configure rather
# than a fixture so it is in place at collection time too; realpath because
# macOS hands out /var/..., a symlink to /private/var/.... A test that needs a
# home of its own still sets HOME itself.

_saved_home_env = {}
_fake_home = None


def pytest_configure(config):
    global _fake_home
    _fake_home = os.path.realpath(tempfile.mkdtemp(prefix="desktop-io-test-home-"))
    for name in ("HOME", "USERPROFILE"):
        _saved_home_env[name] = os.environ.get(name)
        os.environ[name] = _fake_home


@pytest.fixture
def real_home_environ():
    """The environment with the runner's own HOME and USERPROFILE, for
    starting another application.

    The empty home is this suite's, not the desktop's: Windows' Notepad,
    started with USERPROFILE pointing at it, crashes within seconds.
    """
    environ = dict(os.environ)
    for name, value in _saved_home_env.items():
        if value is None:
            environ.pop(name, None)
        else:
            environ[name] = value
    return environ


def pytest_unconfigure(config):
    for name, value in _saved_home_env.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
    if _fake_home is not None:
        shutil.rmtree(_fake_home, ignore_errors=True)


# --- tests that touch the live desktop --------------------------------------
#
# Some platform tests take the foreground, move and resize windows, send real
# keys and mouse events, switch the input source or replace the clipboard.
# On the developer's own machine that gets in the way of whatever they are
# doing, and what they are doing gets in the way of the test. They are marked
# `desktop` and run only with --desktop, which is for a VM. The mark, and
# host_only, are quality-loop's pytest plugin (pyproject.toml's addopts).

from desktop_io.platform.fake import FakeFocusProvider, FakeInputHook
from desktop_io.runtime import Runtime
from desktop_io.vk import init_key_names


@pytest.fixture
def runtime(monkeypatch):
    """A Runtime on fake platform objects, the one the library's layers find.

    Its main-thread dispatcher is left unset, so work for the loop runs
    inline; a test that sets one has it go with the Runtime.
    """
    monkeypatch.setattr(Runtime, "_instance", None)
    made = Runtime(FakeInputHook("ansi"), FakeFocusProvider(), "mac")
    made._read_keyboard_layout()
    return made


@pytest.fixture(autouse=True)
def restore_sys_path():
    before = list(sys.path)
    yield
    sys.path[:] = before


@pytest.fixture
def mac_names():
    return init_key_names("mac", "ansi")


@pytest.fixture
def win_names():
    return init_key_names("windows", "ansi")
