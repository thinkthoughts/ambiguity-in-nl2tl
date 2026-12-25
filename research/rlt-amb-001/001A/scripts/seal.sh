#!/usr/bin/env bash
# seal.sh : maintainer step. Writes SHA256SUMS over every tracked file and a deterministic evidence archive.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
A=evidence/rlt-amb-001A-evidence.tar.gz
git add -A .
self='SHA256SUMS|evidence/ARCHIVE\.sha256|evidence/rlt-amb-001A-evidence\.tar\.gz'
git ls-files | grep -vxE "$self" | LC_ALL=C sort | while read -r f; do sha256sum "$f"; done > /tmp/rltamb-sums.$$
mv /tmp/rltamb-sums.$$ SHA256SUMS
{ cut -c67- SHA256SUMS; echo SHA256SUMS; } | LC_ALL=C sort > /tmp/rltamb-list.$$
tar --owner=0 --group=0 --numeric-owner --mtime=@0 --mode=u=rwX,go=rX --transform='s,^,rlt-amb-001A/,' -cf - -T /tmp/rltamb-list.$$ | gzip -n9 > "$A"
(cd evidence && sha256sum "$(basename "$A")" > ARCHIVE.sha256)
git add -A .
cat evidence/ARCHIVE.sha256
