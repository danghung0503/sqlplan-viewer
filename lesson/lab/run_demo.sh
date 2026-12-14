#!/usr/bin/env bash
# Chạy các file demo, lưu output thô vào out/, tách plan + số đo vào plans/ và results/.
#   ./run_demo.sh 02_seek_scan.sql 03_nonclustered_lookup.sql
#   ./run_demo.sh all          # 00_setup + mọi demo theo thứ tự
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
files=("$@")
if [[ "${1:-}" == all ]]; then files=(00_setup.sql $(ls [0-9][0-9]_*.sql | grep -v '^00_')); fi
for f in "${files[@]}"; do
  name=$(basename "$f" .sql)
  start=$(date +%s)
  if [[ "$name" == 00_setup ]]; then DB=master ./run.sh "$f" > "out/$name.out"; else ./run.sh "$f" > "out/$name.out"; fi
  echo "== $name ($(( $(date +%s) - start )) s)"
  [[ "$name" == 00_setup ]] || python3 extract.py "out/$name.out"
done
