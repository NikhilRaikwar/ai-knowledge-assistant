#!/usr/bin/env bash
# Install, test, and rerun the lexical eval gate. No API key. No model download.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r backend/requirements-dev.txt
test -f .env || cp .env.example .env
.venv/bin/python -m pytest
.venv/bin/python -m eval.run --embeddings lexical --check eval/results/lexical.json
echo "Lexical eval matches eval/results/lexical.json"
echo "BGE numbers: .venv/bin/python -m eval.run --embeddings fastembed --check eval/results/bge-small.json --tolerance 0.02"
echo "That command downloads BAAI/bge-small-en-v1.5 on first use."
