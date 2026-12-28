#!/usr/bin/env bash
# Prüfungen am PC ohne Board und ohne Serato (braucht Python und g++). Die Tests für Windows laufen in GitHub Actions extra.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/make_assets.py --check
python3 laptop/tests/test_companion.py
python3 tests/test_display.py
