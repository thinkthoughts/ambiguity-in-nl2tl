"""A01: provenance, digests, strict JSON, environment."""
import re
import subprocess
import sys

from .common import (BASELINE, CANARY, FF_KEY, HERE, REG, REGISTRATION, REPO, V2_COMMIT, V2_TAG, Recorder, sha256)
from .strictjson import StrictJSONError, load, loads


def git(*a, check=True):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, check=check)


def main():
    R = Recorder("intake")
    anc = lambda a, b: git("merge-base", "--is-ancestor", a, b, check=False).returncode == 0
    parent = git("rev-parse", f"{REGISTRATION}^").stdout.strip()
    R.check("A01-baseline", anc(BASELINE, "HEAD") and parent == BASELINE, dict(registration_parent=parent))
    refs = dict(reversed(l.split("\t")) for l in (HERE / "evidence/intake/upstream-refs.txt").read_text().splitlines() if "\t" in l)
    R.check("A01-upstream-main", refs["refs/heads/main"] == BASELINE, dict(basis="intake ref record; not re-queried offline"))
    R.check("A01-v2-tag", refs["refs/tags/v2"] == V2_TAG and refs["refs/tags/v2^{}"] == V2_COMMIT and anc(V2_COMMIT, BASELINE),
            dict(commits_after_v2=int(git("rev-list", "--count", f"{V2_COMMIT}..{BASELINE}").stdout)))
    data = ["items.json", "answer_key.json", "next_ids.json", "rekeyed.json", "rekey/records.json", "blind/translate.json",
            "blind/enumerate.json", "blind/traces.json"]
    blob = lambda c, f: git("rev-parse", f"{c}:hard_benchmark/{f}").stdout.strip()
    R.check("A01-v2-data", all(blob(V2_COMMIT, f) == blob(BASELINE, f) for f in data), {f: blob(BASELINE, f) for f in data})
    changed = git("diff", "--name-only", BASELINE, "--", ".", ":(exclude)research").stdout.split()
    R.check("A01-tree", not changed, dict(changed=changed))
    R.check("A01-canary", CANARY in git("show", f"{BASELINE}:README.md").stdout and CANARY in (HERE / "README.md").read_text())
    want = dict(reversed(l.split("  ", 1)) for l in (REG / "inputs.sha256").read_text().splitlines())
    bad = [f for f, h in want.items() if not (REPO / f).exists() or sha256(REPO / f) != h]
    ff = loads((REG / "formula_first_inputs.json").read_text())
    bad += [x["path"] for x in ff if git("rev-parse", f"{FF_KEY}:{x['path']}").stdout.strip() != x["blob"]]
    R.check("A01-digests", not bad, dict(files=len(want), git_blobs=len(ff), mismatched=bad))
    import buddy
    import spot
    env = dict(python=sys.version.split()[0], spot=spot.version(), buddy=buddy.bdd_versionstr() if hasattr(buddy, "bdd_versionstr")
               else str(buddy.bdd_versionnum()))
    R.check("A01-env", env["python"] == "3.11.18" and env["spot"] == "2.16.3" and "2.3" in env["buddy"].replace("23", "2.3"), env)
    src = {p.name: p.read_text() for p in (HERE / "rltamb").glob("*.py")}
    calls = sorted(n for n, s in src.items() if re.search(r"^\s*(?:import|from)\s+(?:urllib|http|socket|requests|httpx|openai|anthropic|tinker)\b", s, re.M))
    R.check("A01-no-ai", not calls, dict(modules_scanned=len(src), network_imports=calls,
            upstream="score, consistency, build and question are the only upstream entry points called"))
    readme, res = (REPO / "README.md").read_text(), (REPO / "hard_benchmark/results.md").read_text()
    R.check("A01-paper-identity", all(s in readme for s in ("97 ambiguous items, 294 clear controls, and 878 questions",)) and "`v2` tag" in res,
            dict(basis="search extracts of the abstract; see evidence/intake/paper.md"))
    R.add("A01-paper-tables", "BLOCKED", "paper full text not retrievable in this session")
    for f in want:
        if f.endswith(".json"):
            try:
                load(REPO / f)
                R.add(f"A01-json:{f}", "PASS")
            except StrictJSONError as e:
                R.add(f"A01-json:{f}", "FAIL", str(e))
    R.save()
