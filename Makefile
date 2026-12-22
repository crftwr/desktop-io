VENV := .venv

# Windows, as PuiKit's and Keyhac's Makefiles tell it: Git Bash, MSYS2 and
# Cygwin say so in `uname -s`; ports of GNU Make without `uname` have $(OS).
UNAME_S := $(shell uname -s 2>/dev/null)
ifneq (,$(findstring MINGW,$(UNAME_S))$(findstring MSYS,$(UNAME_S))$(findstring CYGWIN,$(UNAME_S)))
    IS_WINDOWS := 1
else ifeq ($(OS),Windows_NT)
    IS_WINDOWS := 1
endif

ifeq ($(IS_WINDOWS),1)
    PYTHON ?= py
    VENV_PYTHON := $(VENV)/Scripts/python.exe
else
    PYTHON ?= python3
    VENV_PYTHON := $(VENV)/bin/python
endif

# A file stamp, so test and build make the venv the first time and reinstall
# only when pyproject.toml changes.
VENV_STAMP := $(VENV)/.installed

.PHONY: help venv install test test-vm build publish-testpypi tag release-github release-whl \
        release-status clean

help:
	@echo "desktop-io:"
	@echo "  make venv / install - the virtualenv, with desktop-io editable and its dev extra"
	@echo "                        (PYTHON=... names the interpreter)"
	@echo "  make test           - the suite; the desktop tests need --desktop, in a VM"
	@echo "  make test-vm GUEST=qa-win - the suite in a VM, desktop tests included"
	@echo "                        (GUEST=qa-mac too; ARGS= for pytest)"
	@echo "  make build          - sdist + wheel into dist/, checked with twine"
	@echo "  make publish-testpypi - a rehearsal upload to TestPyPI"
	@echo ""
	@echo "  Release, in this order:"
	@echo "  make tag VERSION=x.y.z - preflight, tests, bump __version__, commit, tag, push"
	@echo "  make release-github    - open the GitHub Release at that tag"
	@echo "  make release-whl       - upload sdist + wheel to PyPI, and to the Release"
	@echo "  make release-status    - what has landed so far"

$(VENV_STAMP): pyproject.toml
	@test -x $(VENV_PYTHON) || $(PYTHON) -m venv $(VENV)
	$(VENV_PYTHON) -m pip install -e ".[dev]"
	@touch $(VENV_STAMP)

venv: $(VENV_STAMP)

install: $(VENV_STAMP)

test: $(VENV_STAMP)
	$(VENV_PYTHON) -m pytest

# The VMs (tools/vm.py): GUEST= names one in ~/.config/quality-loop/guests.toml
# (qa-win, qa-mac, the images Keyhac and XeFM test in). The suite runs there
# with --desktop; ARGS= goes to pytest, e.g. ARGS="tests/test_win_focus.py".
ARGS :=
test-vm: $(VENV_STAMP)
	@test -n "$(GUEST)" || { echo "GUEST= names the VM (qa-win, qa-mac)"; exit 1; }
	$(VENV_PYTHON) tools/vm.py $(GUEST) $(ARGS)

# --- Packaging ----------------------------------------------------------------
# build and twine are release tooling, installed on demand. README.md is the
# PyPI description as it is: its links are absolute. `twine check --strict`
# fails a build whose description would not render.
build: $(VENV_STAMP)
	$(VENV_PYTHON) -m pip install --quiet build twine
	rm -rf dist build desktop_io.egg-info
	$(VENV_PYTHON) -m build
	$(VENV_PYTHON) -m twine check --strict dist/*

# The rehearsal for release-whl: the same upload, to TestPyPI.
publish-testpypi: build
	$(VENV_PYTHON) -m twine upload -r testpypi dist/*

# --- Release pipeline (PuiKit's) ------------------------------------------------
#
#   make tag VERSION=x.y.z   bump __version__, commit, tag, push
#   make release-github      open the GitHub Release at that tag
#   make release-whl         sdist + wheel -> PyPI (+ the Release)
#   make release-status      what has landed so far
#
# The version's one source is desktop_io/__init__.py's __version__; pyproject
# derives it. The release-* targets act on the version the checkout is on;
# only `tag` takes VERSION=, and VERSION= on the others names another release.
DESKTOP_IO_VERSION := $(if $(VERSION),$(VERSION),$(shell sed -nE 's/^__version__[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' desktop_io/__init__.py 2>/dev/null | head -1))

define check_gh
test -n "$(DESKTOP_IO_VERSION)" || { echo "ERROR: could not determine version; pass VERSION=x.y.z"; exit 1; }; \
command -v gh >/dev/null 2>&1 || { echo "ERROR: 'gh' not found. Install the GitHub CLI first."; exit 1; }; \
gh auth status >/dev/null 2>&1 || { echo "ERROR: 'gh' is not authenticated. Run 'gh auth login'."; exit 1; }
endef

define check_release_exists
$(check_gh); \
gh release view v$(DESKTOP_IO_VERSION) >/dev/null 2>&1 || { \
	echo "ERROR: GitHub Release v$(DESKTOP_IO_VERSION) does not exist."; \
	echo "       Open it first with 'make release-github'."; \
	exit 1; \
}
endef

# tag: the one target that changes the version. The preflight runs first and
# stops before anything changes; the tests pass before anything is built;
# `make build` runs while the tag is still local, as a gate, and leaves dist/
# for release-whl.
tag: $(VENV_STAMP)
	@test -n "$(VERSION)" || { echo "ERROR: set VERSION, e.g. make tag VERSION=0.1.0"; exit 1; }
	$(VENV_PYTHON) scripts/release_preflight.py "$(VERSION)"
	$(MAKE) test
	$(VENV_PYTHON) scripts/bump_version.py "$(VERSION)"
	git add desktop_io/__init__.py
	git commit -m "Releasing $(VERSION)"
	git tag -a v$(VERSION) -m "$(VERSION)"
	$(MAKE) build
	git push
	git push origin v$(VERSION)
	@echo ""
	@echo "Tagged $(VERSION): commit and tag v$(VERSION), both pushed."
	@echo "Next:"
	@echo "  make release-github    # open the GitHub Release at v$(VERSION)"
	@echo "  make release-whl       # sdist + wheel -> PyPI + the Release"

# release-github: idempotent; --verify-tag refuses a tag GitHub does not have.
release-github:
	@$(call check_gh)
	@git ls-remote --exit-code --tags origin "v$(DESKTOP_IO_VERSION)" >/dev/null 2>&1 || { \
		echo "ERROR: tag v$(DESKTOP_IO_VERSION) is not on origin."; \
		exit 1; \
	}
	@if gh release view v$(DESKTOP_IO_VERSION) >/dev/null 2>&1; then \
		echo "GitHub Release v$(DESKTOP_IO_VERSION) already exists; leaving it as is."; \
	else \
		gh release create v$(DESKTOP_IO_VERSION) --title "v$(DESKTOP_IO_VERSION)" --generate-notes --verify-tag && \
		echo "Opened GitHub Release v$(DESKTOP_IO_VERSION)."; \
	fi

# The names setuptools gives the sdist and wheel: named, so a stale file from
# another version is never swept into an upload.
PYPI_SDIST := dist/desktop_io-$(DESKTOP_IO_VERSION).tar.gz
PYPI_WHEEL := dist/desktop_io-$(DESKTOP_IO_VERSION)-py3-none-any.whl

$(PYPI_SDIST):
	@echo "Python distributions for $(DESKTOP_IO_VERSION) not found; building them first..."
	@$(MAKE) build

# release-whl: a PyPI version can never be uploaded again, so HEAD must sit on
# the tag. Both files also go to the GitHub Release. Needs a PyPI token in
# ~/.pypirc that may upload desktop-io (for its first upload, one for the
# whole account: a project-scoped token needs the project to exist).
release-whl: $(PYPI_SDIST)
	@$(call check_release_exists)
	@git rev-parse -q --verify "v$(DESKTOP_IO_VERSION)^{commit}" >/dev/null || { \
		echo "ERROR: tag v$(DESKTOP_IO_VERSION) not found locally."; \
		exit 1; \
	}
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse "v$(DESKTOP_IO_VERSION)^{commit}")" || { \
		echo "ERROR: HEAD is not at tag v$(DESKTOP_IO_VERSION); the upload would not match the tag."; \
		exit 1; \
	}
	@for f in "$(PYPI_SDIST)" "$(PYPI_WHEEL)"; do \
		test -f "$$f" || { echo "ERROR: $$f missing; run 'make build' from a checkout at v$(DESKTOP_IO_VERSION)."; exit 1; }; \
	done
	$(VENV_PYTHON) -m twine upload "$(PYPI_SDIST)" "$(PYPI_WHEEL)"
	gh release upload v$(DESKTOP_IO_VERSION) "$(PYPI_SDIST)" "$(PYPI_WHEEL)" --clobber
	@echo "Published $(DESKTOP_IO_VERSION) to PyPI and attached both to release v$(DESKTOP_IO_VERSION)."

release-status:
	@test -n "$(DESKTOP_IO_VERSION)" || { echo "ERROR: could not determine version; pass VERSION=x.y.z"; exit 1; }
	@echo "Release v$(DESKTOP_IO_VERSION):"
	@gh release view v$(DESKTOP_IO_VERSION) --json assets \
		--template '{{range .assets}}  GitHub asset: {{.name}}{{"\n"}}{{end}}' \
		2>/dev/null || echo "  (no GitHub Release yet - run 'make release-github')"
	@$(VENV_PYTHON) -c "import json,urllib.request as u; \
		v='$(DESKTOP_IO_VERSION)'; \
		d=json.load(u.urlopen('https://pypi.org/pypi/desktop-io/json')); \
		print('  PyPI: ' + ('published' if v in d['releases'] else 'NOT published'))" \
		2>/dev/null || echo "  PyPI: not published (or no network)"

clean:
	rm -rf build dist *.egg-info .pytest_cache temp
