"""A06: independent scores from raw replies and the class table; comparison with every published cell."""
from . import isolation
isolation.enforce()

import json
import re
from collections import Counter

from . import metrics
from .common import FF_RUNS, HB, MODELS, OUT, REG, SCRATCH, TASKS, Recorder, dump
from .strictjson import load


def subsets(items):
    src = {i["item_id"]: i for i in items}
    out = {"all": lambda i: True, "old": lambda i: src[i]["source"] != "created", "new": lambda i: src[i]["source"] == "created"}
    for t in ("until_end", "followed_by", "scope", "first_occurrence"):
        out[f"type:{t}"] = lambda i, t=t: src[i]["source"] == "created" and t in src[i]["family"].split("+")
    return out


def main():
    R = Recorder("score")
    answers = json.loads((SCRATCH / "answers.json").read_text())
    classes = json.loads((SCRATCH / "classes.json").read_text())
    same = {frozenset(p) for p in json.loads((SCRATCH / "same.json").read_text())}
    items, key = load(HB / "items.json"), load(HB / "answer_key.json")
    ff_items, ff_key = load(SCRATCH / "ff_items.json"), load(SCRATCH / "ff_answer_key.json")
    pub = load(REG / "published.json")["published"]
    subs = subsets(items)

    def results(k, run, table):
        out = {}
        for q, r in k.items():
            cls = lambda f: table[r["item_id"]].get(f) if isinstance(f, str) else None
            out[q] = metrics.outcome(q, r, answers[run].get(q), cls)
        return out

    scores, per_q = {}, {}
    for model, (runs, creator) in MODELS.items():
        own = {i["item_id"] for i in items if creator and i.get("creator") == creator}
        for run in runs:
            per_q[run] = results(key, run, classes["now"])
            scores[run] = {s: metrics.summarise(key, per_q[run], lambda i: i not in own and keep(i)) for s, keep in subs.items()}
    for run in FF_RUNS.values():
        scores[run] = {"all": metrics.summarise(ff_key, results(ff_key, run, classes["ff"]), lambda i: True)}

    # repeat-run agreement, by the documented rule and by meaning
    def eq(f, g):
        return f == g or frozenset((f, g)) in same
    agree, stuck, strict = {}, {}, {}
    for model, (runs, creator) in MODELS.items():
        own = {i["item_id"] for i in items if creator and i.get("creator") == creator}
        a, s, st, asked = Counter(), [], Counter(), Counter()
        for q in sorted(key):
            r = key[q]
            if r["item_id"] in own or not any(q in answers[x] for x in runs):
                continue
            task = TASKS[q[0]]
            asked[task] += 1
            if any(q not in answers[x] for x in runs):
                continue
            o = [per_q[x][q] for x in runs]
            if task == "traces":
                hit = deep = len({x["given"] for x in o}) == 1
            elif task == "translate":
                fs = [answers[x][q].get("formula", "") for x in runs]
                hit = deep = all(x["ok"] == o[0]["ok"] and x["invalid"] == o[0]["invalid"] and x["hit"] == o[0]["hit"] for x in o) and \
                    (o[0]["ok"] or o[0]["invalid"] or all(eq(fs[0], f) for f in fs))
            else:
                hit = all((x["hits"], x["extra"]) == (o[0]["hits"], o[0]["extra"]) for x in o)
                t = classes["now"][r["item_id"]]
                bad = [[f for f in answers[x][q]["formulas"] if not t.get(f)] for x in runs]
                deep = hit and all(all(any(eq(f, g) for g in b) for f in bad[0]) and all(any(eq(f, g) for g in bad[0]) for f in b) for b in bad[1:])
            a[task] += hit
            st[task] += deep
            if hit and not any(x["ok"] for x in o):
                s.append(q)
        agree[model], stuck[model], strict[model] = {t: [a[t], asked[t]] for t in asked}, s, dict(st)
    new = lambda q: key[q]["item_id"].startswith("created:")

    def shown(m, stat="pct"):
        return f"{m[stat]:.1f}"
    def runs_of(p):
        return MODELS[p["model"]][0]
    def values(p, k, sub):
        return [scores[r][sub][k]["pct"] for r in runs_of(p)]

    rows = []
    for p in pub:
        k, want = p["kind"], p.get("expect")
        if k in ("single", "ff"):
            s = scores[FF_RUNS[p["model"]] if k == "ff" else runs_of(p)[p["run"]]][p["subset"]]
            got = []
            for m, e in zip(p["metrics"], want):
                x = s[m]
                got.append({**({"num": x["num"], "den": x["den"]} if "num" in e else {}), **({"pct": shown(x)} if "pct" in e else {})})
        elif k == "mean":
            got = []
            for m, e in zip(p["metrics"], want):
                g = metrics.aggregate(values(p, m, p["subset"]))
                got.append({s: g[s] if s == "mean" else f"{g[s]:.1f}" for s in e})
        elif k == "split":
            got = [metrics.aggregate(values(p, p["metrics"][0], s))["mean"] for s in ("old", "new")]
        elif k == "same":
            n, d = agree[p["model"]][p["task"]]
            got = dict(num=n, den=d, pct=f"{100 * n / d:.1f}")
        elif k == "stuck":
            s = stuck[p["model"]]
            got = dict(total=len(s), old=sum(not new(q) for q in s), new=sum(map(new, s)))
            got = {x: got[x] for x in want}
        elif k == "missing":
            miss = [sum(q[0] == "e" and q not in answers[r] for q in key) for r in runs_of(p)]
            got = dict(total=sum(miss), runs=sum(m > 0 for m in miss))
            if "run" in want:
                got.update(run=max(range(len(miss)), key=lambda i: miss[i]) + 1, run_count=max(miss))
            got = {x: got[x] for x in want}
        elif k == "cost":
            folders = ["deepseek-v4.1-flash", "gpt-5.6-luna"] if p["joint"] else [runs_of(p)[0].split("/")[0]]
            log = [json.loads(l) for f in folders for l in (HB / "runs" / f / "usage.jsonl").read_text().splitlines()]
            cost = [x["usage"].get("cost") for x in log]
            if any(c is None for c in cost):
                R.add(p["case"], "BLOCKED", dict(published=want, reason=f"{sum(c is None for c in cost)} of {len(cost)} usage records carry no cost"))
                continue
            got = f"{sum(cost):.2f}"
        elif k == "stuck_both":
            both = sorted(set(stuck["Astra"]) & set(stuck["Fable"]))
            loose = both
            both = [q for q in both if same_answer(q, answers, key, per_q, eq)]
            got = dict(total=len(both), old=sum(not new(q) for q in both), depends=sum(key[q].get("label") == "depends" for q in both),
                       items=dict(Counter(key[q]["item_id"].split(":")[1] for q in both)))
        elif k == "complete":
            n = {len([q for q in key if q in answers[r]]) for m in p["models"] for r in MODELS[m][0]}
            got = n.pop() if len(n) == 1 else sorted(n)
        elif k == "complete_ff":
            n = {len([q for q in ff_key if q in answers[r]]) for r in FF_RUNS.values()}
            got = n.pop() if len(n) == 1 and len(ff_key) == want else sorted(n)
        elif k in ("range", "max", "below"):
            v = {m: float(metrics.aggregate([scores[r]["all"][p["metric"]]["pct"] for r in MODELS[m][0]])["mean"]) for m in MODELS}
            got = [f"{min(v.values()):.1f}", f"{max(v.values()):.1f}"] if k == "range" else f"{max(v.values()):.1f}" if k == "max" else \
                sum(x < p["limit"] for x in v.values())
        ok = got == want
        note = {}
        if k == "stuck_both":
            note = dict(each_model_consistent_but_models_differ=[q for q in loose if q not in both], intersection_of_the_two_lists=len(loose))
        elif k == "cost" and not ok:
            note = dict(records=len(log), sum_of_cost_details=round(sum((x["usage"].get("cost_details") or {}).get("upstream_inference_cost") or 0 for x in log), 2))
        R.check(p["case"], ok, dict(published=want, recomputed=got, **note))
        rows.append(dict(case=p["case"], source=p["source"], model=p.get("model"), subset=p.get("subset"), what=p.get("metrics") or p.get("task") or k,
                         published=want, recomputed=got, match=ok))
    for c in load(REG / "published.json")["finetune"]["cells"]:
        R.add(c["case"], "BLOCKED", dict(published=c["reported"], reason="no fine-tune predictions committed (finetune/evals is git-ignored)"))
    worse = {f"{m}:{t}": [agree[m][t][0], strict[m][t]] for m in MODELS for t in ("enumerate",)}
    R.check("ADD-03-same", all(b <= a for a, b in worse.values()), dict(documented_vs_by_meaning=worse))
    rep = {}
    for model, (runs, creator) in MODELS.items():
        own = {i["item_id"] for i in items if creator and i.get("creator") == creator}
        es = [per_q[r][q] for r in runs for q in key if q[0] == "e" and key[q]["item_id"] not in own]
        rep[model] = dict(answers=len(es), repeating=sum(x["repeated"] > 0 for x in es), repeating_with_exact_credit=sum(x["repeated"] > 0 and x["ok"] for x in es))
    R.add("N08-observed", "PASS", rep)
    moved = []
    for run, s in scores.items():
        for sub, m in s.items():
            if "q_bal" in m and f"{m['q_bal']['exact']:.1f}" != shown(m["q_bal"]):
                moved.append([run, sub, shown(m["q_bal"]), round(m["q_bal"]["exact"], 4)])
    R.add("ADD-15-exact-rounding", "PASS", dict(cells=sum(len(s) for s in scores.values()), change_at_one_decimal=moved))
    dump(scores, OUT / "scores.json")
    dump(dict(agreement=agree, by_meaning=strict, same_wrong=stuck), OUT / "consistency.json")
    dump(rows, OUT / "published_comparison.json")
    isolation.assert_clean()
    R.save()


def same_answer(q, answers, key, per_q, eq):
    """The same (wrong) answer in all six frontier runs, by the documented rule."""
    runs = MODELS["Astra"][0] + MODELS["Fable"][0]
    o = [per_q[r][q] for r in runs]
    if q[0] == "q":
        return len({x["given"] for x in o}) == 1
    if q[0] == "e":
        return len({(tuple(x["hits"]), x["extra"]) for x in o}) == 1
    fs = [answers[r][q]["formula"] for r in runs]
    return all(x["invalid"] for x in o) or not any(x["invalid"] for x in o) and all(eq(fs[0], f) for f in fs)
