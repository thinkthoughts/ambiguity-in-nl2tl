"""A03 (satisfiability, clear controls), A04, A05 replay: exact decisions by Spot, each negative one with a word that the
independent evaluator confirms."""
from collections import Counter

from . import lasso, ltlind, traceio
from .common import HB, OUT, WITNESSES, Recorder, dump
from .spotpath import solve
from .strictjson import load


def relation(ab, ba):
    """ab / ba: words refuting a->b and b->a, or None."""
    return {(True, True): "equivalent", (True, False): "stronger", (False, True): "weaker"}.get((ab is None, ba is None), "incomparable")


def confirmed(word, a, b, props):
    """The word satisfies a and violates b, by the independent evaluator."""
    w = traceio.witness(word)
    return lasso.holds(ltlind.read_declared(a, props), w) and not lasso.holds(ltlind.read_declared(b, props), w)


def shape(n, rel):
    r = lambda i, j: rel[(i, j)] if i < j else {"stronger": "weaker", "weaker": "stronger"}.get(rel[(j, i)], rel[(j, i)])
    nested = sum(v in ("stronger", "weaker") for v in rel.values())
    if nested == len(rel):
        return "chain"
    if nested == 0:
        return "antichain"
    top = any(all(r(i, j) == "weaker" for j in range(n) if j != i) for i in range(n))
    low = any(all(r(i, j) == "stronger" for j in range(n) if j != i) for i in range(n))
    return {(True, True): "bounded_mixed", (True, False): "weakest_only_mixed", (False, True): "strongest_only_mixed",
            (False, False): "branching_mixed"}[(top, low)]


def state(res):
    return {"timeout": "TIMEOUT", "error": "BLOCKED"}.get(res[0])


def main():
    R = Recorder("spot")
    items = load(HB / "items.json")
    vectors = load(OUT / "independent_semantics.json")["acceptance"]
    jobs = {}
    for it in items:
        i, g = it["item_id"], it["golds"]
        for a in range(len(g)):
            jobs["sv", i, a] = ("satvalid", g[a])
            jobs["clear", i, a] = ("both", it["clears"][a]["gold"], g[a])
            for b in range(a + 1, len(g)):
                jobs["pair", i, a, b] = ("both", g[a], g[b])
                jobs["pair2", i, a, b] = ("both2", g[a], g[b])
                jobs["disjoint", i, a, b] = ("implies", g[a], f"!({g[b]})")
        jobs["joint", i] = ("joint", g, list(it["propositions"]))
        for n, t in enumerate(it["traces"]):
            jobs["acc", i, n] = ("accept", t["word"], g)
    res = solve(jobs, progress="gold checks")
    doc = {x["item_id"]: x["relations"] for x in load(HB / "analysis/interpretation_relations.json")["items"]}
    rels, words, diag, second, docbad, disjoint, shapes, weaker = {}, {}, {}, [], [], 0, Counter(), 0
    for it in items:
        i, g, props = it["item_id"], it["golds"], it["propositions"]
        rel = {}
        for a in range(len(g)):
            r = res["sv", i, a]
            diag[f"{i}#{a}"] = r[1] and dict(satisfiable=r[1][0], valid=r[1][1])
            R.add(f"A03-satvalid:{i}#{a}", state(r) or "PASS", None if r[0] != "ok" else diag[f"{i}#{a}"])
            r = res["clear", i, a]
            R.add(f"A03-clearspot:{i}#{a}", state(r) or ("PASS" if r[1] == [None, None] else "FAIL"), None if r == ("ok", [None, None]) else str(r[1]))
            for b in range(a + 1, len(g)):
                case, r = f"A04-pair:{i}#{a}-{b}", res["pair", i, a, b]
                if state(r):
                    R.add(case, state(r), r[1])
                    continue
                ab, ba = r[1]
                rel[(a, b)] = now = relation(ab, ba)
                sure = (ab is None or confirmed(ab, g[a], g[b], props)) and (ba is None or confirmed(ba, g[b], g[a], props))
                stored = it["relations"][f"{a}-{b}"]
                rels[f"{i}#{a}-{b}"], words[f"{i}#{a}-{b}"] = now, [ab, ba]
                R.check(case, now == stored and now != "equivalent" and sure, dict(relation=now, words_confirmed=sure, **({} if now == stored else {"stored": stored})))
                if res["pair2", i, a, b] != ("ok", [ab is None, ba is None]):
                    second.append(f"{i}#{a}-{b}")
                if doc[i].get(f"{a}-{b}") != now:
                    docbad.append(f"{i}#{a}-{b}")
                disjoint += res["disjoint", i, a, b] == ("ok", None)
        shapes[shape(len(g), rel)] += 1
        weaker += any(v in ("stronger", "weaker") for v in rel.values())
        for n, t in enumerate(it["traces"]):
            r = res["acc", i, n]
            for a in range(len(g)):
                mine = vectors[f"{i}@{n}"][a]
                R.add(f"A05-spot:{i}@{n}#{a}", state(r) or ("PASS" if r[1][a] == mine else "FAIL"),
                      None if r[0] == "ok" and r[1][a] == mine else dict(spot=r[1], independent=mine))
    c = Counter(rels.values())
    R.check("A04-weaker-89", weaker == 89 and len(items) == 97, dict(items_with_strictly_weaker_pair=weaker))
    obs = dict(total=len(rels), nested=c["stronger"] + c["weaker"], incomparable=c["incomparable"], equivalent=c["equivalent"])
    R.check("A04-pairs", obs == dict(total=416, nested=248, incomparable=168, equivalent=0), obs)
    joint = sum(res["joint", it["item_id"]] == ("ok", True) for it in items)
    R.check("A04-disjoint", disjoint == 0 and joint == 97, dict(disjoint_pairs=disjoint, items_with_active_joint_trace=joint))
    want = dict(chain=53, bounded_mixed=11, strongest_only_mixed=2, weakest_only_mixed=8, branching_mixed=15, antichain=8)
    R.check("A04-shapes", dict(shapes) == want, dict(shapes))
    R.check("A04-doc", not docbad and set(doc) == {x["item_id"] for x in items}, docbad or None)
    R.check("ADD-16-single-spot-api", not second, dict(pairs=len(rels), disagree=second))
    dump(dict(relations=rels, satvalid=diag, shapes=dict(shapes)), OUT / "spot_golds.json")
    dump(words, WITNESSES / "gold_pair_words.json")
    R.save()
