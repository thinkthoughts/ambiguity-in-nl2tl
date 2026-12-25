#!/usr/bin/env bash
# verify.sh ENV_DIR OUT_DIR : checks the seal, then compares a replay's results with the sealed ones, byte for byte.
set -uo pipefail
[ $# -eq 2 ] || { echo "usage: verify.sh ENV_DIR OUT_DIR" >&2; exit 2; }
ENV_DIR=$(cd "$1" && pwd) || exit 2
OUT_DIR=$(cd "$2" && pwd) || exit 2
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$HERE" || exit 2
bad=0
say() { if [ "$1" -eq 0 ]; then echo "$2: ok"; else echo "$2: FAILED"; bad=1; fi; }
sha256sum --quiet -c SHA256SUMS; say $? "seal ($(wc -l < SHA256SUMS) files)"
self='SHA256SUMS|evidence/ARCHIVE\.sha256|evidence/rlt-amb-001A-evidence\.tar\.gz'
diff <(git ls-files | grep -vxE "$self" | LC_ALL=C sort) <(cut -c67- SHA256SUMS | LC_ALL=C sort); say $? "seal covers every tracked file"
(cd evidence && sha256sum --quiet -c ARCHIVE.sha256); say $? "archive digest"
awk -F'\t' 'NR>1 && $2!=0 {print "  step failed: "$1; f=1} NR>1 {n++} END {exit (f || n!=10)}' "$OUT_DIR/logs/commands.tsv"; say $? "replay steps (10) exited 0"
diff -r evidence/results "$OUT_DIR/results"; say $? "results byte-identical to the sealed evidence"
"$ENV_DIR/env/bin/python" -I -c 'import json,sys; s=json.load(open(sys.argv[1])); print("cases:", s["total"], s["by_status"]); print("status digest:", s["status_digest"])' "$OUT_DIR/results/summary.json"
[ $bad -eq 0 ] && echo "REPLAY MATCHES" || echo "REPLAY DOES NOT MATCH"
exit $bad
