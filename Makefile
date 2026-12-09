# One-command setup, tests, and the offline eval.
# `make setup` is enough to install. `make eval` reruns the lexical gate CI uses.

PYTHON ?= python3
VENV ?= .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

.PHONY: setup test eval eval-bge eval-colbert api compose

setup:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install -U pip
	$(PIP) install -r backend/requirements-dev.txt
	test -f .env || cp .env.example .env

test:
	$(PY) -m pytest

eval:
	$(PY) -m eval.run --embeddings lexical --check eval/results/lexical.json

eval-bge:
	$(PY) -m eval.run --embeddings fastembed --check eval/results/bge-small.json --tolerance 0.02

eval-colbert:
	$(PY) -m eval.run --embeddings fastembed --colbert --check eval/results/bge-small-colbert.json --tolerance 0.02

api:
	cd backend && ../$(PY) -m uvicorn app.main:app --host 127.0.0.1 --port 8000

compose:
	docker compose up --build
