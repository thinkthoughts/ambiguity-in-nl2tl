#!/usr/bin/env bash
# setup_env.sh ENV_DIR : installs the pinned toolchain into ENV_DIR (conda-forge; every download checked against its SHA-256).
# Needs: curl, tar, bzip2, sha256sum. Runs without root. Uses about 800 MB.
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: setup_env.sh ENV_DIR" >&2; exit 2; }
mkdir -p "$1"
ENV_DIR=$(cd "$1" && pwd)
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
MM=micromamba-2.10.0-1.tar.bz2
MM_SHA=ac4e93e4e20c41525042e7c789efc6a3a615a954dfed52afebe83ddafe4199ad
[ "$(uname -sm)" = "Linux x86_64" ] || { echo "UNSUPPORTED: the lock file is for Linux x86_64" >&2; exit 3; }
if [ ! -x "$ENV_DIR/env/bin/python" ]; then
  curl -fsSL -o "$ENV_DIR/$MM" "https://conda.anaconda.org/conda-forge/linux-64/$MM"
  echo "$MM_SHA  $ENV_DIR/$MM" | sha256sum -c -
  mkdir -p "$ENV_DIR/mm"
  tar -xjf "$ENV_DIR/$MM" -C "$ENV_DIR/mm" bin/micromamba
  MAMBA_ROOT_PREFIX="$ENV_DIR/pkgs-root" "$ENV_DIR/mm/bin/micromamba" create -y --no-rc -p "$ENV_DIR/env" \
    --file "$HERE/toolchain/conda-linux-64.lock" > "$ENV_DIR/install.txt" 2>&1 || { tail -20 "$ENV_DIR/install.txt" >&2; exit 1; }
fi
"$ENV_DIR/env/bin/python" -I - "$HERE/toolchain/conda-linux-64.lock" "$ENV_DIR/env/conda-meta" <<'PY'
import json, pathlib, sys
want = {tuple(l.split("#sha256:")) for l in open(sys.argv[1]).read().splitlines() if l.startswith("http")}
have = {(m["url"], m["sha256"]) for m in (json.loads(p.read_text()) for p in pathlib.Path(sys.argv[2]).glob("*.json"))}
if want != have:
    raise SystemExit(f"environment differs from the lock file: {sorted(want ^ have)[:4]}")
import spot
print(f"environment ok: Python {sys.version.split()[0]}, Spot {spot.version()}, {len(want)} pinned packages")
PY
