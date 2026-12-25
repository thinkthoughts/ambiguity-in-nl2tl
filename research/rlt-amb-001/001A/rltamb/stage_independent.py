"""A02, A03 (reading), A05 without Spot; also re-extracts every committed prediction from its raw reply (A06-extract)."""
from . import isolation
isolation.enforce()

import json
import subprocess

from . import gates, lasso, ltlind, metrics, traceio
from .common import ALL_RUNS, FF_KEY, HB, OUT, REPO, SCRATCH, TASKS, Recorder, dump
from .strictjson import load, loads


def main():
    R = Recorder("independent")
    b = gates.bundle(HB)
    got = gates.counts(b)
    for k, v in gates.EXPECTED.items():
        R.check(f"A02-count-{k}", got[k] == v, dict(expected=v, observed=got[k]))
    items = gates.item_gate(b)
    extra = items.pop("*", [])
    for k, v in items.items():
        R.check(f"A02-item:{k}", not v, v or None)
    q = gates.question_gate(b)
    whole = q.pop("*") + extra
    R.check("A02-set", not whole, whole or None)
    for k, v in q.items():
        R.check(f"A02-q:{k}", not v, v or None)

    unused, vectors = {}, {}
    for it in b["items"]:
        iid, props = it["item_id"], it["propositions"]
        nodes = []
        for g, f in enumerate(it["golds"]):
            try:
                nodes.append(ltlind.read_declared(f, props))
                R.add(f"A03-gold:{iid}#{g}", "PASS")
            except ltlind.LTLSyntaxError as e:
                nodes.append(None)
                R.add(f"A03-gold:{iid}#{g}", "FAIL", str(e))
            try:
                same = ltlind.read_declared(it["clears"][g]["gold"], props) == nodes[g]
                R.check(f"A03-clear:{iid}#{g}", same)
            except ltlind.LTLSyntaxError as e:
                R.add(f"A03-clear:{iid}#{g}", "FAIL", str(e))
            idle = sorted(set(props) - ltlind.aps(nodes[g]))
            if idle:
                unused[f"{iid}#{g}"] = idle
        for n, t in enumerate(it["traces"]):
            shown = traceio.visible(t["trace"], props)
            word = traceio.machine(t["word"], props)
            R.check(f"A05-corr:{iid}@{n}", lasso.canonical(shown) == lasso.canonical(word))
            acc = [lasso.holds(x, shown) for x in nodes]
            vectors[f"{iid}@{n}"] = acc
            for g, a in enumerate(acc):
                R.check(f"A05-acc:{iid}@{n}#{g}", a == t["accepts"][g], None if a == t["accepts"][g] else dict(derived=a))
    by_trace = {(i["item_id"], t["trace"]): (f"{i['item_id']}@{n}", t["label"]) for i in b["items"] for n, t in enumerate(i["traces"])}
    for k, r in b["key"].items():
        if k[0] == "q":
            where, stored = by_trace[(r["item_id"], r["trace"])]
            derived = lasso.label(vectors[where])
            R.check(f"A05-label:{k}", derived == stored == r["label"], None if derived == stored == r["label"] else
                    dict(derived=derived, item=stored, key=r["label"]))
    dump(dict(acceptance=vectors, unused_propositions=unused), OUT / "independent_semantics.json")

    # raw replies -> answers
    now = metrics.batches_from_prompts(HB / "batches")
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", f"{FF_KEY}:hard_benchmark/batches"],
                           capture_output=True, text=True, check=True).stdout.split()
    old = SCRATCH / "ff_batches"
    old.mkdir(parents=True, exist_ok=True)
    for n in names:
        (old / n).write_text(subprocess.run(["git", "-C", str(REPO), "show", f"{FF_KEY}:hard_benchmark/batches/{n}"],
                                            capture_output=True, text=True, check=True).stdout)
    then = metrics.batches_from_prompts(old)
    answers, notes = {}, {}
    for run in ALL_RUNS:
        answers[run] = {}
        for task in TASKS.values():
            plan = {f: ids for f, ids in (then if run.startswith("formula_first") else now).items() if f.startswith(task)}
            a, d = metrics.extract(HB / "runs" / run, task, plan)
            stored = load(HB / "runs" / run / f"{task}.json")
            ids = [x["id"] for x in stored]
            ok = len(ids) == len(set(ids)) and {x["id"]: x for x in stored} == a
            R.check(f"A06-extract:{run}:{task}", ok, None if ok else dict(stored=len(ids), extracted=len(a), differ=sorted(
                set(ids) ^ set(a) | {x["id"] for x in stored if a.get(x["id"]) != x})[:20]))
            answers[run].update(a)
            d = {k: v for k, v in d.items() if v}
            shape = [k for k, v in a.items() if not isinstance(v.get({"translate": "formula", "enumerate": "formulas", "traces": "answer"}[task]),
                     list if task == "enumerate" else str)]
            if shape:
                d["wrong_shape"] = shape
            if d:
                notes[f"{run}:{task}"] = d
    dump(notes, OUT / "extraction_notes.json")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    (SCRATCH / "answers.json").write_text(json.dumps(answers))
    for f in ("items.json", "answer_key.json"):
        (SCRATCH / f"ff_{f}").write_text(subprocess.run(["git", "-C", str(REPO), "show", f"{FF_KEY}:hard_benchmark/{f}"],
                                         capture_output=True, text=True, check=True).stdout)
        loads((SCRATCH / f"ff_{f}").read_text())
    isolation.assert_clean()
    R.save()
