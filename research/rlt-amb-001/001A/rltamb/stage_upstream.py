"""Upstream path: the original scorer, consistency tool, parser and builder, replayed in scratch exports."""
import json
import os
import shutil
import subprocess
import sys

from . import hand, ltlind
from .common import BASELINE, FF_KEY, FF_RUNS, HB, HERE, MODELS, OUT, REPO, SCRATCH, Recorder, dump
from .strictjson import load

LIMIT = 3600
TAGS = {"not": "!", "and": "&", "or": "|", "imply": "->", "iff": "<->"}


def export(commit, name, *paths):
    d = SCRATCH / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(REPO), "archive", commit, *paths], capture_output=True, check=True).stdout
    subprocess.run(["tar", "xf", "-", "-C", str(d)], input=tar, check=True)
    return d


def run(cwd, *args, limit=LIMIT):
    env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
    env.update(PYTHONPATH=".", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=limit)


def score(d, pred, *creator):
    p = run(d, "hard_benchmark/benchmark.py", "score", str(pred), *creator)
    return p, json.loads(p.stdout) if p.returncode == 0 else None


def flat(rep):
    """Upstream report -> the independent metric names."""
    out = {}
    if "translate" in rep:
        t = rep["translate"]
        for a, b in (("t_amb", "ambiguous"), ("t_clear", "clear"), ("t_item", "item_all_or_nothing")):
            out[a] = (t[b]["correct"], t[b]["total"], t[b]["percent"])
    if "enumerate" in rep:
        e = rep["enumerate"]
        out.update(e_exact=(e["exact_set"]["correct"], e["exact_set"]["total"], e["exact_set"]["percent"]),
                   e_all=(e["all_golds_found"]["correct"], e["all_golds_found"]["total"], e["all_golds_found"]["percent"]),
                   e_recall=e["mean_recall"], e_prec=e["mean_precision"])
    if "traces" in rep:
        t = rep["traces"]
        out.update({f"q_{l}": t["by_label"][l] for l in ("yes", "no", "depends")}, q_bal=t["balanced_accuracy"], q_acc=t["accuracy"])
    return out


def mine(s):
    return {k: (v["num"], v["den"], v["pct"]) if k in ("t_amb", "t_clear", "t_item", "e_exact", "e_all") else v["pct"] for k, v in s.items()}


def tree(n):
    if n is None:
        return None
    if n[0] == "atom":
        return ("ap", n[1])
    return (TAGS.get(n[0], n[0]), *map(tree, n[1:]))


def main():
    sys.setrecursionlimit(20000)
    R = Recorder("upstream")
    up = export(BASELINE, "up", "hard_benchmark", "ltl.py", "ltl_equiv.py", "check_candidates.py", "verifier_transport.py")
    shutil.copy(HERE / "rltamb/upstream_driver.py", up / "driver.py")
    scores = load(OUT / "scores.json")
    items, key = load(HB / "items.json"), load(HB / "answer_key.json")
    answers = json.loads((SCRATCH / "answers.json").read_text())
    formulas = {g for i in items for g in i["golds"]}
    for ans in answers.values():
        for q, a in ans.items():
            if q[0] != "q":
                formulas.update(f for f in ([a.get("formula")] if q[0] == "t" else a.get("formulas", [])) if isinstance(f, str))
    runs = [(r, c) for rs, c in MODELS.values() for r in rs]
    row = dict(item_id="x", nl="n", trace=None, propositions={"a": "a pulse occurs"})
    (up / "job.json").write_text(json.dumps(dict(runs=runs, formulas=sorted(formulas), bad=hand.BAD, undeclared=hand.UNDECLARED, row=row)))
    p = run(up, "driver.py", "job.json", "driver_out.json")
    print(p.stdout[-300:], p.stderr[-2000:], flush=True)
    if p.returncode:
        raise RuntimeError("upstream driver failed")
    got = json.loads((up / "driver_out.json").read_text())
    for r, _ in runs:
        a, b = flat(got["reports"][r]), mine(scores[r]["all"])
        R.check(f"A06-upstream:{r}", a == b, None if a == b else dict(upstream=a, independent=b))
    ff = export(FF_KEY, "ffup", "hard_benchmark", "ltl.py", "ltl_equiv.py", "check_candidates.py")
    for r in FF_RUNS.values():
        p, rep = score(ff, HB / "runs" / r)
        ok = rep is not None and flat(rep) == mine(scores[r]["all"])
        R.check(f"A06-upstream:{r}", ok, None if ok else dict(exit=p.returncode, err=p.stderr[-300:], upstream=rep and flat(rep)))
    text = {}
    for m, (rs, creator) in MODELS.items():
        dirs = [f"hard_benchmark/runs/{r}" for r in rs]
        p = run(up, "hard_benchmark/benchmark.py", "consistency", *dirs, *(["--creator", creator] if creator else []))
        text[m] = dict(exit=p.returncode, stdout=p.stdout, stderr=p.stderr)
        name = f"runs/{rs[0].split('/')[0]}/consistency.json"
        same = p.returncode == 0 and (up / "hard_benchmark" / name).read_bytes() == (HB / name).read_bytes()
        content = p.returncode == 0 and load(up / "hard_benchmark" / name) == load(HB / name)
        R.check(f"A06-consistency:{m}", content, dict(byte_identical=same))
    dump(text, OUT / "upstream_consistency_stdout.json")

    def my(f):
        try:
            return ltlind.read(f)
        except ltlind.LTLSyntaxError:
            return None
    deep = lambda t: tuple(deep(x) if isinstance(x, list) else x for x in t) if t is not None else None
    diff = [f for f in sorted(formulas) if tree(deep(got["trees"][f])) != my(f)]
    R.check("ADD-02-ast", not diff, dict(formulas=len(formulas), unreadable=sum(v is None for v in got["trees"].values()), differ=diff[:10], n_differ=len(diff)))
    R.check("N05-syntax-U", all(v == "rejected" for v in got["bad"].values()), [f for f, v in got["bad"].items() if v != "rejected"] or None)
    R.check("N05-atoms-U", all(v is None for v in got["undeclared"].values()), got["undeclared"])
    R.check("N03-U", got["question"][0] == got["question"][1], dict(identity_string=got["question"][0]))

    # command-line controls on small prediction folders
    box = SCRATCH / "preds"
    shutil.rmtree(box, ignore_errors=True)
    def folder(name, **files):
        d = box / name
        d.mkdir(parents=True)
        for t, rows in files.items():
            if rows is not None:
                (d / f"{t}.json").write_text(json.dumps(rows))
        return d
    astra = {t: load(HB / f"runs/astra/{t}.json") for t in ("translate", "enumerate", "traces")}
    base = flat(got["reports"]["astra"])
    quiet = lambda p: p.returncode == 0 and not p.stderr.strip()
    p, rep = score(up, folder("missing", translate=astra["translate"], traces=astra["traces"]), "astra")
    R.check("N06-missing-file-U", quiet(p) and set(rep) == {"translate", "traces"}, dict(exit=p.returncode, tasks=rep and sorted(rep)))
    yes = next(r["id"] for r in astra["traces"] if key[r["id"]]["label"] == "yes" and r["answer"] == "yes" and
               next(i for i in items if i["item_id"] == key[r["id"]]["item_id"]).get("creator") != "astra")
    p, rep = score(up, folder("dup", traces=astra["traces"] + [dict(id=yes, answer="no")]), "astra")
    R.check("N06-duplicate-U", quiet(p) and flat(rep)["q_yes"] < base["q_yes"], dict(exit=p.returncode, before=base["q_yes"], after=rep and flat(rep)["q_yes"]))
    p, rep = score(up, folder("unexpected", traces=astra["traces"] + [dict(id="q9999", answer="yes")]), "astra")
    R.check("N06-unexpected-U", quiet(p) and flat(rep)["q_acc"] == base["q_acc"], dict(exit=p.returncode))
    seen = {}
    for c in ("Astra", "nobody"):
        p, rep = score(up, folder(f"creator-{c}", translate=astra["translate"]), c)
        seen[c] = [quiet(p), rep and flat(rep)["t_amb"][1]]
    R.check("N06-creator-U", all(v == [True, 97] for v in seen.values()), {k: dict(silent=v[0], items_scored=v[1]) for k, v in seen.items()})
    p, rep = score(up, folder("depends", traces=[dict(id=k, answer="depends") for k in key if k[0] == "q"]))
    R.check("N07-always-depends-U", quiet(p) and {k: flat(rep)[k] for k in ("q_yes", "q_no", "q_depends", "q_bal", "q_acc")} ==
            dict(q_yes=0.0, q_no=0.0, q_depends=100.0, q_bal=33.3, q_acc=50.3), rep)
    st = load(SCRATCH / "strategies.json")
    by = {i["item_id"]: i for i in items}
    gold = lambda r: by[r["item_id"]]["golds"][st["weakest"][r["item_id"]]]
    bits = lambda r: next(t for t in by[r["item_id"]]["traces"] if t["trace"] == r["trace"])["accepts"][st["weakest"][r["item_id"]]]
    p, rep = score(up, folder("weakest", translate=[dict(id=k, formula=gold(r)) for k, r in key.items() if r.get("kind") == "ambiguous"],
                              enumerate=[dict(id=k, formulas=[gold(r)]) for k, r in key.items() if k[0] == "e"],
                              traces=[dict(id=k, answer="yes" if bits(r) else "no") for k, r in key.items() if k[0] == "q"]))
    f = flat(rep)
    got_u = {k: f[k] for k in ("t_amb", "e_exact", "e_all", "e_recall", "e_prec", "q_yes", "q_no", "q_depends", "q_bal")}
    R.check("N07-weakest-U", quiet(p) and f["t_amb"][:2] == (97, 97) and f["e_exact"][0] == 0 and f["e_all"][0] == 0 and f["q_bal"] == 66.7 and f["q_depends"] == 0.0, got_u)
    E = {k: r for k, r in key.items() if k[0] == "e"}
    p1, r1 = score(up, folder("extra", enumerate=[dict(id=k, formulas=r["golds"] + [st["probe"][r["item_id"]]]) for k, r in E.items()]))
    p2, r2 = score(up, folder("repeat", enumerate=[dict(id=k, formulas=r["golds"] + [f"!!({r['golds'][0]})"]) for k, r in E.items()]))
    f1, f2 = flat(r1), flat(r2)
    R.check("N08-extra-U", quiet(p1) and quiet(p2) and f1["e_all"][0] == 97 and f1["e_exact"][0] == 0 and f2["e_exact"][0] == 97,
            dict(with_extra=[f1["e_all"], f1["e_exact"], f1["e_prec"]], with_repeat=[f2["e_exact"], f2["e_prec"]]))

    # flipped key label in a separate export
    bad = export(BASELINE, "flip", "hard_benchmark/items.json", "hard_benchmark/answer_key.json", "hard_benchmark/benchmark.py", "ltl.py", "ltl_equiv.py", "check_candidates.py")
    k2, i2 = load(bad / "hard_benchmark/answer_key.json"), load(bad / "hard_benchmark/items.json")
    k2[yes]["label"] = "no"
    next(t for i in i2 if i["item_id"] == k2[yes]["item_id"] for t in i["traces"] if t["trace"] == k2[yes]["trace"])["label"] = "no"
    (bad / "hard_benchmark/answer_key.json").write_text(json.dumps(k2))
    (bad / "hard_benchmark/items.json").write_text(json.dumps(i2))
    p, rep = score(bad, folder("flip", traces=astra["traces"]), "astra")
    R.check("N01-U", quiet(p) and flat(rep)["q_acc"] < base["q_acc"], dict(exit=p.returncode, before=base["q_acc"], after=rep and flat(rep)["q_acc"]))

    # builder replay
    names = ["items.json", "answer_key.json", "next_ids.json", "blind/translate.json", "blind/enumerate.json", "blind/traces.json"]
    b = export(BASELINE, "build", "hard_benchmark/rekeyed.json", "hard_benchmark/benchmark.py", "hard_benchmark/answer_key.json",
               "hard_benchmark/next_ids.json", "ltl.py", "ltl_equiv.py", "check_candidates.py")
    p = run(b, "hard_benchmark/benchmark.py", "build")
    if p.returncode:
        R.add("ADD-04-build", "BLOCKED", dict(exit=p.returncode, err=p.stderr[-500:]))
    else:
        same = {n: (b / "hard_benchmark" / n).read_bytes() == (HB / n).read_bytes() for n in names}
        R.add("ADD-04-build", "PASS", dict(byte_identical=same, tail=p.stdout.splitlines()[-2:]))
    R.save()
