#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m py_compile fashion_agent/*.py
python3 -m pytest -q
echo 'Validated Python entry point: fashion_agent.main'
