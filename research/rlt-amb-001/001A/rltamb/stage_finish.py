"""A08: one status per registered case, merged table, summary and status digest."""
import hashlib
import json
import subprocess
from collections import Counter

from . import gates
from .common import BASELINE, OUT, REG, REPO, SCRATCH, Recorder, dump


def registered():
    rows = []
    for f in ("case_manifest.jsonl", "addendum_001.jsonl"):
        rows += [json.loads(l) for l in (REG / f).read_text().splitlines()]
    return rows


def main():
    R = Recorder("finish")
    git = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, check=True).stdout.split("\n")
    changed = [x for x in git("diff", "--name-only", BASELINE, "--", ".", ":(exclude)research") +
               git("status", "--porcelain", "--", ".", ":(exclude)research") if x]
    R.check("A08-canonical", not changed, changed or None)
    R.add("A08-second-host", "NOT_RUN", "independent VPS replay; see VPS_ACCEPTANCE.md")
    cases = registered()
    ids = [c["case"] for c in cases]
    rows = [json.loads(l) for p in sorted((SCRATCH / "stages").glob("*.jsonl")) if p.stem != "finish" for l in p.read_text().splitlines()]
    trial = rows + list(R.rows.values()) + [dict(case="A08-complete", status="PASS")]
    problems = gates.case_gate(ids, trial)
    R.check("A08-complete", not problems, dict(registered=len(ids), problems=problems[:20]))
    R.save()
    table = {r["case"]: r for r in rows + list(R.rows.values())}
    merged = [dict(table.get(c["case"], dict(case=c["case"], status="NOT_RUN", detail="no result recorded")), check=c["check"], path=c["path"]) for c in cases]
    (OUT / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in merged))
    by = {}
    for r in merged:
        by.setdefault(r["check"], Counter())[r["status"]] += 1
    digest = hashlib.sha256("".join(f"{r['case']}\t{r['status']}\n" for r in merged).encode()).hexdigest()
    dump(dict(total=len(merged), by_status=dict(Counter(r["status"] for r in merged)), by_check={k: dict(v) for k, v in by.items()},
              status_digest=digest, not_pass=[dict(case=r["case"], status=r["status"]) for r in merged if r["status"] != "PASS" and
                                              not r["case"].startswith("A06-FT")]), OUT / "summary.json")
    print((OUT / "summary.json").read_text())
    if problems:
        raise SystemExit(1)
