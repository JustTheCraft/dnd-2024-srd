#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
if [ -x .venv/bin/python ] && [ -z "${PYTHON:-}" ]; then
  PY=.venv/bin/python
fi
"$PY" tools/dump_blocks.py > /tmp/srd-extraction.log
"$PY" tools/build_site.py
"$PY" tools/check_tables.py
if [ "${SKIP_PDF_VERIFICATION:-0}" != "1" ]; then
  "$PY" tools/verify_tables.py
fi
"$PY" tools/table_report.py
"$PY" tools/check_links.py
rm -rf docs
cp -a site docs
