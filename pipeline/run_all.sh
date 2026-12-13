#!/usr/bin/env bash
# Rebuild everything from config/ + data/ (the README rerun). Usage: ./run_all.sh [seeds]   (default 10)
# Each step only reads what earlier steps wrote; build/ is regenerated, never hand-edited.
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
SEEDS="${1:-10}"
if [ ! -x "$PY" ]; then
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
fi
echo "== 1. measured County data: parse + verify";  $PY src/parse_county_counts.py && $PY src/parse_county_timing.py && $PY src/verify_counts.py
echo "== 2. corridor dataset";                     $PY src/derive.py
echo "== 3. optimizer input";                      $PY src/to_optimizer.py
echo "== 4. SUMO network";                         $PY src/build_network.py
echo "== 5. SUMO demand";                          $PY src/build_demand.py 2>&1 | grep -v "Reading up to"
echo "== 6. timing plans";                         $PY src/plans.py
echo "== 7. SUMO runs ($SEEDS seeds per plan)";    rm -rf build/runs; $PY src/run_sumo.py --seeds "$SEEDS"
echo "== 8. validation";                           $PY src/validate.py county-current
echo "== 9. report tables + figures";              $PY src/report_tables.py
$PY src/review_page.py
$PY src/sim_export.py && node sim/validate.js 5 && $PY src/site_page.py && $PY src/code_page.py
echo "done: open REVIEW.html · publish: npx wrangler@4 pages deploy build/site --project-name bigbend-signal-study --branch main"
