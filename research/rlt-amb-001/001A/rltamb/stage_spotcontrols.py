"""A07 and ADD controls that need exact decisions."""
import random

from . import gates, lasso, ltlind, metrics, traceio
from .common import HB, OUT, Recorder
from .spotpath import solve
from .stage_spot import confirmed, relation
from .strictjson import load


def random_formula(rng, props, depth):
    if depth == 0 or rng.random() < 0.15:
        return ("ap", rng.choice(props))
    op = rng.choice(["!", "X", "F", "G", "&", "|", "->", "<->", "U", "R", "W", "M"])
    if op in "!XFG":
        return (op, random_formula(rng, props, depth - 1))
    return (op, random_formula(rng, props, depth - 1), random_formula(rng, props, depth - 1))


def spot_word(lasso_, props):
    states, loop = lasso_
    letter = lambda s: " & ".join(p if p in s else "!" + p for p in props)
    return "; ".join([letter(s) for s in states[:loop]] + ["cycle{" + "; ".join(letter(s) for s in states[loop:]) + "}"])


def main():
    R = Recorder("spotcontrols")
    pairs = {"P01-S": ("a -> b", "!a | b", "equivalent"), "P02-S": ("X F b", "F b", "stronger"), "P03-S": ("a U b", "a W b", "stronger"),
             "P04-S": ("a M b", "a R b", "stronger"), "P05-S": ("F G a", "G F a", "stronger")}
    forms = [("X^2 a", "X X a"), ("a U b U c", "a U (b U c)"), ("a W b W c", "a W (b W c)"), ("!a U b", "(!a) U b"), ("X a U b", "(X a) U b"),
             ("a & b U c", "a & (b U c)"), ("a -> b -> c", "a -> (b -> c)"), ("a M b", "b U (a & b)"), ("a R b", "b W (a & b)"), ("a R b", "!(!a U !b)")]
    jobs = {k: ("both", a, b) for k, (a, b, _) in pairs.items()}
    jobs.update({("form", i): ("both", a, b) for i, (a, b) in enumerate(forms)})
    items = load(HB / "items.json")
    rels = load(OUT / "spot_golds.json")["relations"]
    dup = next(i for i in items if i["item_id"] == "retained:until_termination_007")
    jobs["dup"] = ("both", dup["golds"][0], f"!!({dup['golds'][0]})")
    extra = {}
    for it in items:  # an inequivalent valid extra: F p & F !p-style probes, first one that differs from every gold
        p = list(it["propositions"])
        extra[it["item_id"]] = [f"G ({p[0]} & {p[1]})", f"F ({p[0]} & X !{p[1]})", f"G !{p[0]}"]
        for e, f in enumerate(extra[it["item_id"]]):
            for g, h in enumerate(it["golds"]):
                jobs["extra", it["item_id"], e, g] = ("both", f, h)
        jobs["again", it["item_id"]] = ("both", f"!!({it['golds'][0]})", it["golds"][0])
    rng = random.Random("RLT-AMB-001A/ADD-01")
    trials = []
    for n in range(3000):
        props = ["a", "b", "c"][:rng.randrange(1, 4)]
        f = ltlind.show(random_formula(rng, props, rng.randrange(1, 6))).replace('"', "")
        w = lasso.make([[p for p in props if rng.random() < .5] for _ in range(rng.randrange(4))],
                       [[p for p in props if rng.random() < .5] for _ in range(rng.randrange(1, 5))])
        trials.append((f, w))
        jobs["rand", n] = ("accept", spot_word(w, props), [f])
    res = solve(jobs)
    for k, (a, b, want) in pairs.items():
        s, v = res[k]
        ok = s == "ok" and relation(*v) == want and (v[0] is None or confirmed(v[0], a, b, "ab")) and (v[1] is None or confirmed(v[1], b, a, "ab"))
        R.check(k, ok, dict(relation=relation(*v) if s == "ok" else s, words=v))
    bad = [forms[i] for i in range(len(forms)) if res["form", i] != ("ok", [None, None])]
    R.check("P06-S", not bad, dict(forms=len(forms), wrong=bad))
    R.check("N04-dup-gold-S", res["dup"] == ("ok", [None, None]))
    got = [res["rand", n] for n in range(len(trials))]
    mine = [lasso.holds(ltlind.read(f), w) for f, w in trials]
    bad = [n for n, (g, m) in enumerate(zip(got, mine)) if g != ("ok", [m])]
    R.check("ADD-01-random", not bad, dict(pairs=len(trials), satisfied=sum(mine), distinct_formulas=len({f for f, _ in trials}), disagree=bad[:10]))

    # strategies scored with the independent scorer
    key = load(HB / "answer_key.json")
    by = {i["item_id"]: i for i in items}
    weakest = {}
    for it in items:
        n = len(it["golds"])
        rel = lambda i, j: rels[f"{it['item_id']}#{i}-{j}"] if i < j else {"stronger": "weaker", "weaker": "stronger"}.get(
            rels[f"{it['item_id']}#{j}-{i}"], rels[f"{it['item_id']}#{j}-{i}"])
        weakest[it["item_id"]] = next(i for i in range(n) if not any(rel(i, j) == "stronger" for j in range(n) if j != i))
    every = lambda i: True
    t = {k: r for k, r in key.items() if r.get("kind") == "ambiguous"}
    e = {k: r for k, r in key.items() if k[0] == "e"}
    q = {k: r for k, r in key.items() if k[0] == "q"}
    s1 = metrics.summarise(t, {k: metrics.outcome(k, r, dict(formula="w"), lambda f, r=r: [weakest[r["item_id"]]]) for k, r in t.items()}, every)
    s2 = metrics.summarise(e, {k: metrics.outcome(k, r, dict(formulas=["w"]), lambda f, r=r: [weakest[r["item_id"]]]) for k, r in e.items()}, every)
    got = dict(translate_ambiguous=s1["t_amb"], enumerate_exact=s2["e_exact"], enumerate_all=s2["e_all"], recall=s2["e_recall"]["pct"], precision=s2["e_prec"]["pct"])
    R.check("N07-weakest", s1["t_amb"]["num"] == 97 and s2["e_exact"]["num"] == 0 and s2["e_all"]["num"] == 0, got)
    def one(r):
        tr = next(x for x in by[r["item_id"]]["traces"] if x["trace"] == r["trace"])
        return dict(answer="yes" if tr["accepts"][weakest[r["item_id"]]] else "no")
    s3 = metrics.summarise(q, {k: metrics.outcome(k, r, one(r), None) for k, r in q.items()}, every)
    got = {k: s3[k]["pct"] for k in ("q_yes", "q_no", "q_depends", "q_bal", "q_acc")}
    R.check("N07-one-reading-traces", got == dict(q_yes=100.0, q_no=100.0, q_depends=0.0, q_bal=66.7, q_acc=got["q_acc"]), got)

    probe, fail = {}, []
    for it in items:
        i = it["item_id"]
        for x in range(3):
            rs = [res["extra", i, x, g] for g in range(len(it["golds"]))]
            if all(r[0] == "ok" and r[1] != [None, None] for r in rs):
                probe[i] = extra[i][x]
                break
        if i not in probe or res["again", i] != ("ok", [None, None]):
            fail.append(i)
    def table(r):
        golds = by[r["item_id"]]["golds"]
        m = {g: [n] for n, g in enumerate(golds)}
        m[f"!!({golds[0]})"] = [0]
        m[probe[r["item_id"]]] = []
        return m.get
    s4 = {k: metrics.outcome(k, r, dict(formulas=r["golds"] + [probe[r["item_id"]]]), table(r)) for k, r in e.items()}
    s5 = {k: metrics.outcome(k, r, dict(formulas=r["golds"] + [f"!!({r['golds'][0]})"]), table(r)) for k, r in e.items()}
    R.check("N08-extra", not fail and all(x["all"] and not x["ok"] for x in s4.values()), dict(items=len(s4), without_probe=fail))
    R.check("N08-duplicate", not fail and all(x["ok"] and x["repeated"] == 1 for x in s5.values()), dict(items=len(s5), exact=sum(x["ok"] for x in s5.values())))
    from .common import SCRATCH, dump
    dump(dict(weakest=weakest, probe=probe), SCRATCH / "strategies.json")
    R.save()
