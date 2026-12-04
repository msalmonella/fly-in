# ---------------------------------------------------------------------------
#  Fly-in :: build helpers
# ---------------------------------------------------------------------------

PYTHON  ?= python3
VENV    := .venv
VENV_PY := $(VENV)/bin/python

# Use the virtual environment when it exists, the system python otherwise.
PY      := $(if $(wildcard $(VENV_PY)),$(VENV_PY),$(PYTHON))

ENTRY   := fly_in.py
MAP     ?= maps/easy/01_linear_path.txt
# Extra options for fly_in.py, e.g. ARGS="--visual --check".
ARGS    ?=
# Maps shipped with the subject, replayed by `make check`.
SUBJECT_MAPS := $(wildcard maps/easy/*.txt) $(wildcard maps/medium/*.txt) \
                $(wildcard maps/hard/*.txt) $(wildcard maps/challenger/*.txt)

MYPY_FLAGS := --warn-return-any --warn-unused-ignores \
              --ignore-missing-imports --disallow-untyped-defs \
              --check-untyped-defs

.PHONY: install run debug check clean lint lint-strict test

$(VENV_PY):
	$(PYTHON) -m venv $(VENV)

install: $(VENV_PY)
	$(VENV_PY) -m pip install --upgrade pip
	$(VENV_PY) -m pip install -r requirements.txt

run:
	$(PY) $(ENTRY) $(ARGS) $(MAP)

debug:
	$(PY) -m pdb $(ENTRY) $(ARGS) $(MAP)

check:
	@for map in $(SUBJECT_MAPS); do \
		echo "== $$map"; \
		$(PY) $(ENTRY) --check $$map > /dev/null || exit 1; \
	done

clean:
	find . -path ./$(VENV) -prune -o -type d -name "__pycache__" \
		-exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache

lint:
	$(PY) -m flake8 .
	$(PY) -m mypy . $(MYPY_FLAGS)

lint-strict:
	$(PY) -m flake8 .
	$(PY) -m mypy . --strict

test:
	$(PY) -m pytest -q tests
