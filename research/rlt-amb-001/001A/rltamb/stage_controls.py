"""A07 and ADD controls on the independent path."""
from . import isolation
isolation.enforce()

import hashlib
import json
import re
from collections import Counter
from fractions import Fraction

from . import gates, hand, lasso, ltlind, metrics, traceio
from .common import HB, HERE, MODELS, OUT, REG, REPO, SCRATCH, Recorder
from .strictjson import StrictJSONError, load, loads

W = lambda pre, cyc: lasso.make([set(s) for s in pre], [set(s) for s in cyc])
val = lambda f, w: lasso.holds(ltlind.read(f), w)


def rejects(fn, *a):
    try:
        fn(*a)
        return False
    except (ltlind.LTLSyntaxError, lasso.LassoError, StrictJSONError):
        return True


def main():
    R = Recorder("controls")
    b = gates.bundle(HB)
    items = {i["item_id"]: i for i in b["items"]}
    base = gates.full_gate(b)
    if base:
        raise RuntimeError(f"unmodified benchmark is not clean, mutation results would be meaningless: {base[:3]}")

    bat = lasso.battery(["a", "b"])
    R.check("P01-I", all(val("a -> b", w) == val("!a | b", w) for w in bat), dict(words=len(bat)))
    w = W(["b"], [""])
    R.check("P02-I", val("F b", w) and not val("X F b", w))
    w = W([], ["a"])
    R.check("P03-I", val("a W b", w) and not val("a U b", w))
    w = W([], ["b"])
    R.check("P04-I", val("a R b", w) and not val("a M b", w))
    wrong = [(w, f) for w, fs in hand.VALUES for f, v in fs.items() if val(f, W(*w)) != bool(v)]
    R.check("P05-I", not wrong, dict(hand_values=sum(len(f) for _, f in hand.VALUES), wrong=wrong))
    bad = [t for t, tree in hand.TREES.items() if ltlind.read(t) != tree]
    R.check("P06-I", not bad, dict(trees=len(hand.TREES), wrong=bad))
    weak, strong, only_weak = "a W b", "a U b", W([], ["a"])
    vec = [val(weak, only_weak), val(strong, only_weak)]
    R.check("P07-I", [lasso.label(x) for x in ([1, 1], [1, 0], [0, 0])] == ["yes", "depends", "no"] and lasso.label(vec) == "depends", dict(vector=vec))

    # N01, N02: one mutation at a time, each judged by the trace gate or question gate
    tally = Counter()
    for it in b["items"]:
        for t in it["traces"]:
            for g in range(len(t["accepts"])):
                m = dict(t, accepts=[x ^ (i == g) for i, x in enumerate(t["accepts"])])
                tally["bits", bool(gates.trace_gate(it, m))] += 1
            for l in metrics.LABELS:
                if l != t["label"]:
                    tally["labels", bool(gates.trace_gate(it, dict(t, label=l)))] += 1
            p = next(iter(it["propositions"]))
            states, loop = traceio.visible(t["trace"], it["propositions"])
            flipped = (tuple([states[0] ^ {p}, *states[1:]]), loop)
            tally["visible", bool(gates.trace_gate(it, dict(t, trace=traceio.spell(flipped, it["propositions"]))))] += 1
            lit = re.compile(rf"(!?)\b{re.escape(p)}\b")
            word = lit.sub(lambda x: p if x[1] else "!" + p, t["word"], count=1)
            tally["word", bool(gates.trace_gate(it, dict(t, word=word)))] += 1
    keyflip = Counter()
    for k, r in b["key"].items():
        if k[0] == "q":
            old = r["label"]
            for l in metrics.LABELS:
                if l != old:
                    r["label"] = l
                    hit = [i for i, t in enumerate(items[r["item_id"]]["traces"]) if t["trace"] == r["trace"]][0]
                    keyflip[items[r["item_id"]]["traces"][hit]["label"] != r["label"]] += 1
            r["label"] = old
    for case, k in (("N01-bits", "bits"), ("N02-visible", "visible"), ("N02-word", "word")):
        R.check(case, tally[k, False] == 0 and tally[k, True] > 0, dict(mutants=tally[k, True] + tally[k, False], rejected=tally[k, True]))
    R.check("N01-labels", tally["labels", False] == 0 and keyflip[False] == 0, dict(item_side_mutants=tally["labels", True], key_side_mutants=keyflip[True]))

    def mutated(change, *gate_fns):
        m = gates.clone(b)
        change(m)
        out = []
        for g in gate_fns or (gates.count_gate, gates.item_gate, gates.question_gate):
            v = g(m)
            out += v if isinstance(v, list) else [x for vs in v.values() for x in vs]
        return out
    first = b["items"][0]["item_id"]
    q0 = b["blind"]["translate"][0]
    p0 = next(iter(q0["propositions"]))
    def blind_prop(m): m["blind"]["translate"][0]["propositions"][p0] += " never"
    def item_prop(m): m["items"][0]["propositions"][next(iter(m["items"][0]["propositions"]))] += " never"
    def blind_nl(m): m["blind"]["enumerate"][3]["nl"] += " Always."
    def key_nl(m): m["key"]["q0007"]["nl"] += " Always."
    def all_sides(m):
        p = next(iter(m["items"][0]["propositions"]))
        for x in (m["items"][0], next(r for r in m["rekeyed"] if r["item_id"] == first)):
            x["propositions"][p] += " never"
        for rows in m["blind"].values():
            for r in rows:
                if m["key"][r["id"]]["item_id"] == first:
                    r["propositions"][p] += " never"
    v = [mutated(blind_prop), mutated(item_prop)]
    R.check("N03-prop-one-side", all(v), [x[0] for x in v if x])
    v = [mutated(blind_nl), mutated(key_nl)]
    R.check("N03-nl-one-side", all(v), [x[0] for x in v if x])
    m = gates.clone(b)
    all_sides(m)
    survivors = gates.full_gate(m)
    digest_differs = hashlib.sha256(json.dumps(m["items"], indent=2, ensure_ascii=False).encode()).digest() != hashlib.sha256((HB / "items.json").read_bytes()).digest()
    same_when_clean = hashlib.sha256(json.dumps(b["items"], indent=2, ensure_ascii=False).encode()).digest() == hashlib.sha256((HB / "items.json").read_bytes()).digest()
    R.check("N03-both-sides", not survivors and digest_differs and same_when_clean, dict(equality_violations=survivors, digest_catches=digest_differs))
    prompts = {p.name: p.read_text() for p in (HB / "batches").glob("*.txt")}
    hashes = {getattr(hashlib, a)(t.encode()).hexdigest() for t in prompts.values() for a in ("md5", "sha1", "sha256")}
    bound = []
    for p in (HB / "runs").rglob("*"):
        if p.is_file():
            t = p.read_text()
            if any(h in t for h in hashes) or "Answer only from this message" in t:
                bound.append(str(p.relative_to(HB)))
    R.check("N03-replay-binding", not bound, dict(files_scanned=sum(p.is_file() for p in (HB / "runs").rglob("*")), carrying_prompt_identity=bound))

    # N04
    R.check("N04-dup-blind", bool(mutated(lambda m: m["blind"]["traces"].append(dict(m["blind"]["traces"][0])))))
    raw = (HB / "answer_key.json").read_text()
    dup = raw.replace('"t0002": {', '"t0001": {', 1)
    R.check("N04-dup-json-key", dup != raw and rejects(loads, dup) and len(json.loads(dup)) == len(b["key"]) - 1)
    R.check("N04-missing", all([mutated(lambda m: m["blind"]["traces"].pop()), mutated(lambda m: m["key"].pop("e0001"))]))
    def unknown_q(m): m["key"]["q9999"] = dict(m["key"]["q0001"])
    def unknown_i(m): m["key"]["t0001"]["item_id"] = "retained:none"
    R.check("N04-unknown", all([mutated(unknown_q), mutated(unknown_i)]))
    clear = next(k for k, r in b["key"].items() if r.get("kind") == "clear")
    n = len(items[b["key"][clear]["item_id"]]["golds"])
    vs = []
    for idx in ((b["key"][clear]["reading"] + 1) % n, n, -1, None):
        vs.append(mutated(lambda m, i=idx: m["key"][clear].update(reading=i)))
    R.check("N04-reading", all(vs), dict(mutants=len(vs)))
    quiet = [i["item_id"] for i in b["items"] if None in gates.gold_pair_words(i).values()]
    it = gates.clone(items["retained:until_termination_007"])
    it["golds"] = [it["golds"][0], f"!!({it['golds'][0]})"]
    R.check("N04-dup-gold-I", gates.gold_pair_words(it)[(0, 1)] is None, dict(real_items_this_screen_also_flags=quiet, resolved_by="Spot words in A04"))

    # N05
    ok = [f for f in hand.BAD if not rejects(ltlind.read, f)]
    R.check("N05-syntax", not ok, dict(tried=len(hand.BAD), accepted=ok))
    ok = [f for f in hand.UNDECLARED if not rejects(ltlind.read_declared, f, ["a", "b"])]
    R.check("N05-atoms", not ok, dict(tried=len(hand.UNDECLARED), accepted=ok))
    ok = [k for k, (v, w) in hand.LASSO_BAD.items() if v is not None and not rejects(traceio.visible, v, ["a", "b"]) or
          w is not None and not rejects(traceio.machine, w, ["a", "b"])]
    R.check("N05-lasso", not ok, dict(tried=len(hand.LASSO_BAD), accepted=ok))

    # N06: strict gate over a real run
    run = {t: load(HB / f"runs/astra/{t}.json") for t in gates.PREFIX.values()}
    clean = gates.strict_run_gate(run, b["key"], b["items"], "astra")
    gate = lambda pred, creator="astra": gates.strict_run_gate(pred, b["key"], b["items"], creator)
    R.check("N06-missing-file", not clean and "enumerate: file absent" in gate({**run, "enumerate": None}))
    conflicting = run["traces"] + [dict(run["traces"][0], answer="never")]
    R.check("N06-duplicate", any("conflicting" in x for x in gate({**run, "traces": conflicting})))
    R.check("N06-unexpected", any("unexpected id q9999" in x for x in gate({**run, "traces": run["traces"] + [dict(id="q9999", answer="yes")]})))
    R.check("N06-creator", bool(gate(run, "Astra")) and bool(gate(run, "neon")))

    # N07
    key = b["key"]
    res = {k: metrics.outcome(k, r, dict(answer="depends"), None) for k, r in key.items() if k[0] == "q"}
    s = metrics.summarise({k: key[k] for k in res}, res, lambda i: True)
    got = {k: s[k]["pct"] for k in ("q_yes", "q_no", "q_depends", "q_bal", "q_acc")}
    R.check("N07-always-depends", got == dict(q_yes=0.0, q_no=0.0, q_depends=100.0, q_bal=33.3, q_acc=50.3), got)

    # N09
    want = dict(reversed(l.split("  ", 1)) for l in (REG / "inputs.sha256").read_text().splitlines())
    data = bytearray((HB / "items.json").read_bytes())
    before = hashlib.sha256(data).hexdigest() == want["hard_benchmark/items.json"]
    data[len(data) // 2] ^= 1
    R.check("N09-input", before and hashlib.sha256(data).hexdigest() != want["hard_benchmark/items.json"])
    box = SCRATCH / "sealbox"
    box.mkdir(parents=True, exist_ok=True)
    (box / "a.json").write_text('{"x": 1}\n')
    sums = f"{hashlib.sha256((box / 'a.json').read_bytes()).hexdigest()}  a.json\n"
    good = gates.seal_gate(box, sums)
    (box / "a.json").write_text('{"x": 2}\n')
    altered = gates.seal_gate(box, sums)
    (box / "a.json").unlink()
    R.check("N09-output", not good and altered == ["altered a.json"] and gates.seal_gate(box, sums) == ["missing a.json"])
    sc = load(OUT / "scores.json")
    stale = dict(sc, **{"astra": sc["fable"]})
    ans, cl = json.loads((SCRATCH / "answers.json").read_text()), json.loads((SCRATCH / "classes.json").read_text())["now"]
    own = {i["item_id"] for i in b["items"] if i.get("creator") == "astra"}
    fresh = metrics.summarise(key, {q: metrics.outcome(q, r, ans["astra"].get(q), lambda f, i=r["item_id"]: cl[i].get(f)) for q, r in key.items()}, lambda i: i not in own)
    R.check("N09-stale", json.loads(json.dumps(fresh)) == sc["astra"]["all"] and json.loads(json.dumps(fresh)) != stale["astra"]["all"])
    ids = [json.loads(l)["case"] for l in (REG / "case_manifest.jsonl").read_text().splitlines()]
    rows = [dict(case=c, status="PASS") for c in ids]
    R.check("N09-cases", not gates.case_gate(ids, rows) and all(gates.case_gate(ids, x) for x in (
        rows[1:], rows + [dict(case="A99", status="PASS")], rows + rows[:1], [dict(rows[0], status="OK")] + rows[1:])))

    supplementary(R, b)
    isolation.assert_clean()
    R.save()


def supplementary(R, b):
    ft = load(REG / "published.json")["finetune"]
    # ADD-05: attainable percentages. Known denominators: 97, 294, 97, 97, 97, 196.
    den = dict(t_amb=97, t_clear=294, t_item=97, e_exact=97, e_all=97, q_depends=196)
    off = []
    n = 0
    for r in ft["rows"]:
        for k, d in den.items():
            n += 1
            if r["values"][k] not in {f"{round(100 * i / d, 1):.1f}" for i in range(d + 1)}:
                off.append([r["name"], k, r["values"][k], d])
    R.check("ADD-05-ft-grain", not off, dict(checked=n, unattainable=off))
    # ADD-06/07: overall = (58 old + 39 new) / 97, with every printed value uncertain by 0.05
    pick = {"Inkling-2-Mini v2 GRPO40": "Inkling-2-Mini | GRPO v2 F2 (s40)", "Qwen4-35B v2 GRPO40": "Qwen4-35B-A3B | GRPO v2 F2 (s40)",
            "DeepSeek-V4.1 v2 GRPO20": "DeepSeek-V4.1-Flash-1214 | GRPO v2 F2 (s20)", "DeepSeek-V4.1 v2 GRPO40": "DeepSeek-V4.1-Flash-1214 | GRPO v2 F2 (s40)"}
    by = {r["name"]: r["values"] for r in ft["rows"]}
    for case, i, k in (("ADD-06-ft-recall", 0, "e_recall"), ("ADD-07-ft-precision", 1, "e_prec")):
        rows = []
        for s in ft["split"]:
            mix = (58 * Fraction(s["old"][i]) + 39 * Fraction(s["new"][i])) / 97
            got = Fraction(by[pick[s["name"]]][k])
            rows.append(dict(row=s["name"], section3=float(got), weighted_section4=round(float(mix), 2), agrees=abs(mix - got) <= Fraction(1, 10)))
        R.check(case, all(x["agrees"] for x in rows), rows)
    fam = {}
    for r in ft["rows"]:
        d, bal = float(r["values"]["q_depends"]), float(r["values"]["q_bal"])
        # "88-90%" read at whole-percent precision
        fam.setdefault(r["name"].split(" | ")[0], []).append((r["name"].split(" | ")[1], d, bal, 87.5 <= d < 90.5 and 89.7 <= bal <= 91.6))
    R.check("ADD-08-ft-checkpoint", len(fam) == 3 and all(any(x[3] for x in v) for v in fam.values()),
            {f: [x[:3] for x in v if x[3]] or dict(none=[x[:3] for x in v if x[0].startswith("GRPO")]) for f, v in fam.items()})

    # ADD-09: the filled sheet
    sheet = (HB / "review/rekey_review_created_filled.md").read_text()
    keyed = load(HB / "review/rekey_review_created_key.json")
    marks = {}
    for part in re.split(r"^## Item ", sheet, flags=re.M)[1:]:
        num = int(part.split("\n", 1)[0])
        for line in part.splitlines():
            if re.match(r"\| R\d+ \|", line):
                c = [x.strip() for x in re.split(r"(?<!\\)\|", line)[1:-1]]
                marks[(num, c[0])] = (c[-1].upper(), c[1].strip("`").replace("\\|", "|"))
    pairs, blank, moved = [], 0, []
    for it in keyed:
        for r in it["readings"]:
            m, f = marks.pop((it["item"], r["reading"]))
            if f != r["formula"]:
                moved.append([it["item"], r["reading"]])
            votes = sum(v == "reasonable" for v in r["votes"].values())
            if m in ("Y", "YES", "N", "NO"):
                pairs.append((m[0] == "Y", r["kept"], votes))
            else:
                blank += 1
    n = len(pairs)
    agree = sum(h == k for h, k, _ in pairs)
    ph, pk = Fraction(sum(h for h, _, _ in pairs), n), Fraction(sum(k for _, k, _ in pairs), n)
    pe = ph * pk + (1 - ph) * (1 - pk)
    got = dict(items=len(keyed), rated=n, blank=blank, agree=agree, kappa=round(float((Fraction(agree, n) - pe) / (1 - pe)), 2),
               both_keep=sum(h and k for h, k, _ in pairs), both_drop=sum(not h and not k for h, k, _ in pairs),
               human_yes_judge_drop=sum(h and not k for h, k, _ in pairs), those_with_one_vote=sum(h and not k and v == 1 for h, k, v in pairs),
               human_no_judge_keep=sum(k and not h for h, k, _ in pairs))
    R.check("ADD-09-human", got == dict(items=10, rated=60, blank=8, agree=48, kappa=0.56, both_keep=35, both_drop=13, human_yes_judge_drop=12,
                                        those_with_one_vote=12, human_no_judge_keep=0) and not moved and not marks, got)

    # ADD-10: votes
    rec = {r["item_id"]: r for r in load(HB / "rekey/records.json")}
    bad, seen, unanimous = [], 0, 0
    split = Counter()
    for iid, r in rec.items():
        for g in r["groups"]:
            if g.get("votes"):
                seen += 1
                yes = sum(v == "reasonable" for v in g["votes"].values())
                split[(len(g["votes"]), yes)] += 1
                if bool(g.get("kept")) != (yes >= 2):
                    bad.append([iid, g["reading_id"], yes, g.get("kept")])
            elif g.get("kept"):
                bad.append([iid, g.get("reading_id"), "kept without votes"])
    for it in b["items"]:
        kept = [g["formula"] for g in rec[it["item_id"]]["groups"] if g.get("kept")]
        if kept != it["golds"]:
            bad.append([it["item_id"], "golds are not the kept readings in order"])
    golds = Counter(sum(v == "reasonable" for v in g["votes"].values()) for it in b["items"] for g in rec[it["item_id"]]["groups"] if g.get("kept"))
    R.check("ADD-10-votes", not bad, dict(voted_readings=seen, vote_table={f"{y} of {t}": c for (t, y), c in sorted(split.items())},
            gold_support={f"{k} of 3": v for k, v in sorted(golds.items())}, exceptions=bad[:10]))

    # ADD-11: prompts
    want = {}
    for t, rows in b["blind"].items():
        for r in rows:
            want[r["id"]] = f"id: {r['id']}\nPropositions: " + "; ".join(f"{k} = {v}" for k, v in r["propositions"].items()) + \
                f"\nStatement: {r['nl']}" + (f"\nTrace: {r['trace']}" if t == "traces" else "")
    have, files = {}, sorted((HB / "batches").glob("*.txt"))
    for p in files:
        for block in p.read_text().split("\nItems:\n\n", 1)[1].rstrip("\n").split("\n\nid: "):
            block = block if block.startswith("id: ") else "id: " + block
            q = block.split("\n", 1)[0][4:]
            if q in have:
                have[q] = "duplicate"
            else:
                have[q] = block
    diff = sorted(k for k in set(want) | set(have) if want.get(k) != have.get(k))
    R.check("ADD-11-batches", not diff and len(files) == 31, dict(files=len(files), questions=len(have), differ=diff[:10]))

    # ADD-12: vacuity
    accepted = vac = allvac = yes = silent = 0
    for it in b["items"]:
        nodes = [ltlind.read_declared(g, it["propositions"]) for g in it["golds"]]
        for t in it["traces"]:
            w = traceio.visible(t["trace"], it["propositions"])
            v = [lasso.trigger_vacuous(x, w) for x, a in zip(nodes, t["accepts"]) if a]
            accepted += len(v)
            vac += sum(v)
            if t["label"] == "yes":
                yes += 1
                allvac += all(v)
                silent += not any(w[0])
    R.add("ADD-12-vacuity", "PASS", dict(accepted_pairs=accepted, accepted_only_because_no_trigger_fires=vac, yes_traces=yes,
          yes_traces_where_every_reading_is_trigger_vacuous=allvac, yes_traces_with_no_proposition_ever_true=silent))

    # ADD-13: roles
    creators = {i["creator"] for i in b["items"] if i.get("creator")}
    judges = {j for r in rec.values() for g in r["groups"] for j in (g.get("votes") or {})}
    evaluated = {p.name for p in (HB / "runs").iterdir() if p.name != "formula_first"}
    short = lambda s: {x.split("/")[-1].lower() for x in s}
    overlap = dict(creator_evaluated=sorted(short(creators) & short(evaluated)), judge_evaluated=sorted(short(judges) & short(evaluated)),
                   creator_judge=sorted(short(creators) & short(judges)))
    R.check("ADD-13-models", not any(overlap.values()), dict(creators=sorted(creators), judges=sorted(judges), evaluated=sorted(evaluated), overlap=overlap,
            same_vendor_judge_and_evaluated=sorted({j.split("/")[0] for j in judges if any(e.startswith(j.split("/")[0]) for e in evaluated)})))
    use = {}
    for f in ("claude-haiku-5.5", "deepseek-v4.1-flash", "gpt-5.6-luna", "qwen3.8-flash"):
        rows = [json.loads(l) for l in (HB / f"runs/{f}/usage.jsonl").read_text().splitlines()]
        use[f] = dict(records=len(rows), with_cost=sum(r["usage"].get("cost") is not None for r in rows), sum=round(sum(r["usage"].get("cost") or 0 for r in rows), 4))
    R.check("ADD-14-usage", all(u["with_cost"] == u["records"] for u in use.values()), use)

    # ADD-17: do the supplied traces separate every gold pair?
    apart, never = 0, []
    for it in b["items"]:
        for i in range(len(it["golds"])):
            for j in range(i + 1, len(it["golds"])):
                if any(t["accepts"][i] != t["accepts"][j] for t in it["traces"]):
                    apart += 1
                else:
                    never.append(f"{it['item_id']}#{i}-{j}")
    R.add("ADD-17-coverage", "PASS", dict(separated=apart, not_separated=len(never), items_affected=len({x.split('#')[0] for x in never}), pairs=never))
