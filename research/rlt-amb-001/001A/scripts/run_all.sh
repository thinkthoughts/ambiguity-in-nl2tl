#!/usr/bin/env bash
# run_all.sh ENV_DIR OUT_DIR : runs every stage offline; OUT_DIR (empty or new) gets results/, witnesses/, logs/ and scratch/.
# Exit 0: every registered case has a status. FAIL statuses are findings, listed in results/summary.json.
# Nonzero: a step did not finish or the case list is incomplete.
set -uo pipefail
[ $# -eq 2 ] || { echo "usage: run_all.sh ENV_DIR OUT_DIR" >&2; exit 2; }
ENV_DIR=$(cd "$1" && pwd) || exit 2
mkdir -p "$2"; OUT_DIR=$(cd "$2" && pwd) || exit 2
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
PY="$ENV_DIR/env/bin/python"
[ -z "$(ls -A "$OUT_DIR")" ] || { echo "OUT_DIR must be empty: $OUT_DIR" >&2; exit 2; }
mkdir -p "$OUT_DIR/results" "$OUT_DIR/logs" "$OUT_DIR/scratch"
export RLTAMB_OUT="$OUT_DIR/results" RLTAMB_SCRATCH="$OUT_DIR/scratch"
printf 'step\texit\tseconds\tcommand\n' > "$OUT_DIR/logs/commands.tsv"
{ date -u +%FT%TZ; uname -srm; git -C "$HERE" rev-parse HEAD
  "$PY" -I -c 'import sys, spot; print("Python", sys.version.split()[0], "Spot", spot.version())'; } > "$OUT_DIR/logs/host.txt"
rc=0
step() {
  local name=$1 t0=$SECONDS code; shift
  echo "== $name"
  "$@" > "$OUT_DIR/logs/$name.stdout.txt" 2> "$OUT_DIR/logs/$name.stderr.txt"; code=$?
  printf '%s\t%s\t%s\t%s\n' "$name" "$code" "$((SECONDS - t0))" "python -I ${*:3}" | sed "s#$HERE/##g" >> "$OUT_DIR/logs/commands.tsv"
  tail -n 40 "$OUT_DIR/logs/$name.stdout.txt" | cut -c1-240
  [ "$code" -eq 0 ] || { tail -n 20 "$OUT_DIR/logs/$name.stderr.txt" >&2; echo "step $name exited $code" >&2; rc=1; }
}
step tests "$PY" -I "$HERE/tests/test_rltamb.py"
for s in intake independent spot classify score controls spotcontrols upstream finish; do
  step "$s" "$PY" -I "$HERE/run_stage.py" "stage_$s"
done
exit $rc
