"""Exact equivalence of every distinct committed prediction with every gold of its item, plus the repeat-run comparisons."""
import json
from collections import Counter

from . import lasso, ltlind, traceio
from .common import FF_RUNS, HB, MODELS, OUT, SCRATCH, Recorder, dump
from .spotpath import solve
from .strictjson import load


def main():
    R = Recorder("classify")
    answers = json.loads((SCRATCH / "answers.json").read_text())
    now = ({i["item_id"]: i for i in load(HB / "items.json")}, load(HB / "answer_key.json"))
    old = ({i["item_id"]: i for i in load(SCRATCH / "ff_items.json")}, load(SCRATCH / "ff_answer_key.json"))
    pairs, invalid, node = {}, Counter(), {}

    def valid(text, props):
        k = (text, tuple(props))
        if k not in node:
            try:
                node[k] = ltlind.read_declared(text, props)
            except ltlind.LTLSyntaxError:
                node[k] = None
        return node[k]

    uses = 0
    seen_formulas = set()
    for run, ans in answers.items():
        items, key = old if run.startswith("formula_first") else now
        for q, a in ans.items():
            if q[0] == "q":
                continue
            it = items[key[q]["item_id"]]
            for f in ([a.get("formula", "")] if q[0] == "t" else a.get("formulas", [])):
                uses += 1
                seen_formulas.add((it["item_id"], f if isinstance(f, str) else json.dumps(f)))
                if valid(f, it["propositions"]) is None:
                    invalid[run] += 1
                    continue
                for g in it["golds"]:
                    pairs[(f, g)] = it
    # repeat-run pairs: formulas wrong in every run, and enumerate extras
    rep = {}
    for model, (runs, _) in MODELS.items():
        for q, r in now[1].items():
            if q[0] == "q" or any(q not in answers[x] for x in runs):
                continue
            it = now[0][r["item_id"]]
            lists = [[a["formula"]] if q[0] == "t" else a["formulas"] for a in (answers[x][q] for x in runs)]
            ok = lambda f: valid(f, it["propositions"]) is not None
            for other in lists[1:]:
                for f in filter(ok, lists[0]):
                    for g in filter(ok, other):
                        if f != g and (f, g) not in pairs and (g, f) not in pairs:
                            rep[(f, g)] = it
    print(f"    {uses} formula answers, {len(seen_formulas)} distinct per item, {sum(invalid.values())} invalid uses; "
          f"{len(pairs)} prediction/gold pairs, {len(rep)} repeat-run pairs", flush=True)

    # one independent truth row per formula over supplied and battery words
    words, rows = {}, {}
    def row(text, it):
        props = tuple(it["propositions"])
        w = words.setdefault((it["item_id"], len(it["traces"])), None) or words.__setitem__((it["item_id"], len(it["traces"])),
            [traceio.visible(t["trace"], props) for t in it["traces"]] + lasso.battery(props)) or words[(it["item_id"], len(it["traces"]))]
        k = (text, it["item_id"], len(it["traces"]))
        if k not in rows:
            n = valid(text, it["propositions"])
            rows[k] = [lasso.holds(n, x) for x in w]
        return rows[k]

    everything = {**rep, **pairs}
    res = solve({p: ("both", *p) for p in everything}, progress="prediction equivalence")
    undecided, conflict, unconfirmed, equal, by_battery, by_word = [], [], [], {}, 0, 0
    for (f, g), it in everything.items():
        s, v = res[(f, g)]
        if s != "ok":
            undecided.append([it["item_id"], f, g, s, v])
            continue
        eq = v == [None, None]
        equal[(f, g)] = eq
        apart = row(f, it) != row(g, it)
        if eq:
            if apart:
                conflict.append([it["item_id"], f, g])
        else:
            for w, a, b in ((v[0], f, g), (v[1], g, f)):
                if w is not None:
                    x = traceio.witness(w)
                    if not (lasso.holds(valid(a, it["propositions"]), x) and not lasso.holds(valid(b, it["propositions"]), x)):
                        unconfirmed.append([it["item_id"], a, b, w])
            by_battery += apart
            by_word += not apart
    n_eq = sum(equal.values())
    R.add("A06-classify", "PASS" if not undecided else ("TIMEOUT" if any(u[3] == "timeout" for u in undecided) else "FAIL"),
          dict(formula_answers=uses, invalid_answers=sum(invalid.values()), prediction_gold_pairs=len(pairs),
               repeat_run_pairs=len(rep), undecided=undecided[:20]))
    R.check("A06-cert-ineq", not unconfirmed, dict(inequivalent=len(equal) - n_eq, also_separated_by_supplied_or_battery_word=by_battery,
            separated_only_by_solver_word=by_word, unconfirmed=unconfirmed[:20]))
    R.check("A06-cert-eq", not conflict, dict(equivalent=n_eq, contradicted_by_a_word=conflict[:20]))
    table = {}
    for name, (items, key) in (("now", now), ("ff", old)):
        t = table[name] = {}
        for run, ans in answers.items():
            if run.startswith("formula_first") != (name == "ff"):
                continue
            for q, a in ans.items():
                if q[0] == "q":
                    continue
                it = items[key[q]["item_id"]]
                for f in ([a.get("formula", "")] if q[0] == "t" else a.get("formulas", [])):
                    if isinstance(f, str) and f not in t.setdefault(it["item_id"], {}):
                        t[it["item_id"]][f] = None if valid(f, it["propositions"]) is None else \
                            [i for i, g in enumerate(it["golds"]) if equal.get((f, g))]
    (SCRATCH / "classes.json").write_text(json.dumps(table))
    (SCRATCH / "same.json").write_text(json.dumps([[f, g] for (f, g), e in equal.items() if e]))
    dump(dict(invalid_formula_answers=dict(invalid)), OUT / "classify_summary.json")
    R.save()
