"""Builds the registration: published figures (transcribed by script from the frozen Markdown), input digests and the
case manifest. Reads structure only. Run once, before any check; the outputs are then frozen and committed."""
import json
import re
import subprocess
from pathlib import Path

from .common import ALL_RUNS, FF_KEY, FF_RUNS, HB, MODELS, REG, REPO, dump, sha256
from .strictjson import load

NUM = r"(\d+(?:\.\d+)?)"


def tables(md):
    """[(heading, header cells, [row cells])] for every pipe table."""
    out, head, rows = [], "", []
    for line in md.splitlines() + [""]:
        if line.startswith("#"):
            head = line.lstrip("# ").strip()
        if line.startswith("|"):
            rows.append([c.strip().replace("**", "").replace("*", "") for c in re.split(r"(?<!\\)\|", line)[1:-1]])
        elif rows:
            out.append((head, rows[0], rows[2:]))
            rows = []
    return out


METRIC = [("translate, ambiguous", ["t_amb"]), ("translate ambiguous", ["t_amb"]), ("translate, clear", ["t_clear"]),
          ("translate, item all-or-nothing", ["t_item"]), ("enumerate, exact set", ["e_exact"]),
          ("enumerate exact set", ["e_exact"]), ("enumerate, all golds found", ["e_all"]),
          ("enumerate all golds found", ["e_all"]), ("enumerate, mean recall / precision", ["e_recall", "e_prec"]),
          ("traces, `yes` / `no`", ["q_yes", "q_no"]), ("traces, `depends`", ["q_depends"]),
          ("traces `depends`", ["q_depends"]), ("traces, balanced accuracy", ["q_bal"]), ("traces, overall accuracy", ["q_acc"])]


def metric(name):
    return next((m for p, m in METRIC if name.startswith(p)), None)


def single(cell):
    """One cell of a one-run table: list of {num, den, pct} parts."""
    parts = []
    for p in cell.split(" / "):
        if m := re.fullmatch(rf"(\d+)/(\d+)(?: = {NUM}%)?", p):
            parts.append(dict(num=int(m[1]), den=int(m[2]), **({"pct": m[3]} if m[3] else {})))
        else:
            parts.append(dict(pct=re.fullmatch(rf"{NUM}%", p)[1]))
    return parts


def multi(cell):
    if m := re.fullmatch(rf"{NUM} \[{NUM}, {NUM}\]", cell):
        return [dict(mean=m[1], min=m[2], max=m[3])]
    return [dict(mean=re.fullmatch(NUM, p)[1]) for p in cell.split(" / ")]


def published():
    t = tables((HB / "results.md").read_text())
    one, kinds, three, ten, split, ff = t[0], t[1], t[2], t[3], t[4], t[5]
    P = []
    def add(table, row, col, **kw):
        P.append(dict(case=f"A06-{table}-r{row + 1:02}c{col}", source=f"hard_benchmark/results.md {table}", **kw))
    for r, cells in enumerate(one[2]):
        for c, col in enumerate(one[1][1:], 1):
            model, subset = col.split(", ")
            add("T1", r, c, kind="single", model=model, run=0, subset=subset, metrics=metric(cells[0]), expect=single(cells[c]))
    for r, cells in enumerate(kinds[2]):
        for c, col in enumerate(kinds[1][2:], 2):
            add("T2", r, c, kind="single", model=cells[1], run=0, subset="type:" + cells[0].strip("`"),
                metrics=metric(col), expect=single(cells[c]))
    for table, src in (("T3", three), ("T4", ten)):
        for r, cells in enumerate(src[2]):
            for c, col in enumerate(src[1][1:], 1):
                model, cell = re.sub(r" \(.*", "", col), cells[c]
                if metric(cells[0]):
                    add(table, r, c, kind="mean", model=model, subset="all", metrics=metric(cells[0]), expect=multi(cell))
                elif cells[0].startswith("same answer"):
                    m = re.fullmatch(rf"(\d+)/(\d+) = {NUM}%", cell)
                    add(table, r, c, kind="same", model=model, task=cells[0].split(": ")[1],
                        expect=dict(num=int(m[1]), den=int(m[2]), pct=m[3]))
                elif cells[0].startswith("same wrong"):
                    m = re.fullmatch(r"(\d+) questions(?: \((\d+) old, (\d+) new\))?", cell)
                    add(table, r, c, kind="stuck", model=model,
                        expect=dict(total=int(m[1]), **({"old": int(m[2]), "new": int(m[3])} if m[2] else {})))
                elif cells[0].startswith("missing enumerate"):
                    add(table, r, c, kind="missing", model=model, text=cell, expect={
                        "0": dict(total=0), "14, all in run 4": dict(total=14, runs=1, run=4, run_count=14),
                        "21 in 6 runs (16 in run 1)": dict(total=21, runs=6, run=1, run_count=16),
                        "16 in 7 runs (8 in run 10)": dict(total=16, runs=7, run=10, run_count=8)}[cell])
                elif cells[0].startswith("cost"):
                    if cell:
                        joint = "DeepSeek and Luna" in cell
                        add(table, r, c, kind="cost", model=model, joint=joint, expect=re.search(NUM, cell)[1])
                else:
                    raise ValueError(cells[0])
    for r, cells in enumerate(split[2]):
        for c, model in enumerate(split[1][1:], 1):
            add("T5", r, c, kind="split", model=model, metrics=metric(cells[0]), expect=cells[c].split(" / "))
    for r, cells in enumerate(ff[2]):
        for c, model in enumerate(ff[1][1:], 1):
            add("T6", r, c, kind="ff", model=model, subset="all", metrics=metric(cells[0]), expect=single(cells[c]))
    # Prose and README claims, transcribed by hand.
    H = lambda n, src, **kw: P.append(dict(case=f"A06-H{n:02}", source=src, **kw))
    rm = "README.md headline"
    mean = lambda m, k, v, sub="all": dict(kind="mean", model=m, subset=sub, metrics=[k], expect=[dict(mean=v)])
    n = 1
    for m, vals in (("Astra", "84.7 52.8 85.5 93.5"), ("Fable", "80.5 39.5 53.3 83.0")):
        for k, v in zip(("t_amb", "e_all", "q_depends", "q_bal"), vals.split()):
            H(n, rm + " (mean of 3 runs)", **mean(m, k, v)); n += 1
    for m, v in (("Haiku 5.5", "23.6"), ("DeepSeek V4.1 Flash", "7.6"), ("GPT-5.6 Luna", "2.3"), ("Qwen 3.8 Flash", "33.0")):
        H(n, rm + " (mean of 10 runs)", **mean(m, "q_depends", v)); n += 1
    for m, vals in (("Astra", "73.7 36.8 0.0 93.9 94.5"), ("Fable", "65.0 20.0 15.0 56.1 85.4")):
        for k, v in zip(("t_amb", "e_all", "e_exact", "q_depends", "q_bal"), vals.split()):
            H(n, rm + ", 39 new items, checked as run 1", kind="single", model=m, run=0, subset="new", metrics=[k],
              expect=[dict(pct=v)]); n += 1
    for m, v in (("Haiku 5.5", "3.6"), ("DeepSeek V4.1 Flash", "5.9"), ("GPT-5.6 Luna", "2.8"), ("Qwen 3.8 Flash", "12.6")):
        H(n, rm + ", 39 new items", **mean(m, "e_all", v, "new")); n += 1
    for m, v in (("GPT-5.6 Luna", "3.4"), ("Qwen 3.8 Flash", "45.1")):
        H(n, rm + ", 39 new items", **mean(m, "q_depends", v, "new")); n += 1
    H(n, "results.md prose: 13 questions wrong the same way in all 6 frontier runs, all old, 8 of them depends traces",
      kind="stuck_both", expect=dict(total=13, old=13, depends=8, items={
          "until_termination_006": 2, "negation_scope_003": 2, "negation_scope_012": 2, "until_termination_001": 1,
          "until_termination_002": 1, "until_termination_003": 1, "joint_separate_011": 1, "same_later_005": 1,
          "same_later_011": 1, "or_scope_003": 1})); n += 1
    H(n, "results.md prose: every Astra and Fable run answered all 878 questions", kind="complete", models=["Astra", "Fable"],
      expect=878); n += 1
    H(n, "results.md prose: every formula-first run answered its 466 questions", kind="complete_ff", expect=466); n += 1
    H(n, "arXiv 2612.36541v1 abstract: clear translation spans 85.8 to 98.6 over six models", kind="range", metric="t_clear",
      expect=["85.8", "98.6"]); n += 1
    H(n, "arXiv 2612.36541v1 abstract: best exact enumeration is 30.3", kind="max", metric="e_exact", expect="30.3"); n += 1
    H(n, "arXiv 2612.36541v1 abstract: four of six models recognise disagreement under 35 percent of the time",
      kind="below", metric="q_depends", limit=35, expect=4)
    return P


def finetune():
    t = tables((REPO / "finetune/RESULTS.md").read_text())
    main = next(x for x in t if x[1][0] == "Model" and "Stage / Data" in x[1])
    ood = next(x for x in t if "pred count" in x[1][-1])
    rows, cells = [], []
    for r, c in enumerate(main[2]):
        if c[0].startswith("Reference"):
            continue
        name = f"{re.sub(r' .*', '', c[0])} | {c[1].replace('`', '')}"
        vals = dict(t_amb=c[3], t_clear=c[4], t_item=c[5], e_exact=c[6], e_all=c[7], e_recall=c[8].split(" / ")[0],
                    e_prec=c[8].split(" / ")[1], q_bal=c[9].split(" ")[0], q_depends=re.search(r"\((.*)\)", c[9])[1])
        vals = {k: v.strip("%") for k, v in vals.items()}
        rows.append(dict(row=r + 1, name=name, values=vals))
        cells += [dict(case=f"A06-FT3-r{r + 1:02}-{k}", source="finetune/RESULTS.md section 3", name=name, metric=k, reported=v)
                  for k, v in vals.items()]
    split = []
    for r, c in enumerate(ood[2]):
        old, new, new4 = ([x.strip("% ") for x in c[i].split(" / ")] for i in (1, 2, 3))
        split.append(dict(row=r + 1, name=c[0].replace("`", ""), old=old, new=new, new4=new4, counts=c[4].replace("`", "")))
        for lab, v in (("old", old), ("new", new), ("new4", new4)):
            cells += [dict(case=f"A06-FT4-r{r + 1:02}-{lab}-{k}", source="finetune/RESULTS.md section 4", name=c[0], metric=k,
                           reported=x) for k, x in zip(("e_recall", "e_prec"), v)]
    return dict(rows=rows, split=split, cells=cells)


def inputs():
    fixed = ["README.md", "DATASET_PROCESS.md", "LICENSE", "ltl.py", "ltl_equiv.py", "check_candidates.py",
             "hard_benchmark/README.md", "hard_benchmark/benchmark.py", "hard_benchmark/rekey.py", "hard_benchmark/results.md",
             "hard_benchmark/items.json", "hard_benchmark/answer_key.json", "hard_benchmark/next_ids.json",
             "hard_benchmark/rekeyed.json", "hard_benchmark/rekey/records.json", "hard_benchmark/created/dataset.json",
             "hard_benchmark/analysis/interpretation_relations.json", "hard_benchmark/analysis/analyze_interpretation_relations.py",
             "finetune/RESULTS.md", "finetune/eval_tinker.py", "finetune/eval_hard_benchmark.py"]
    paths = {REPO / p for p in fixed}
    for pat in ("blind/*.json", "batches/*.txt", "review/*", "runs/**/*"):
        paths |= {p for p in HB.glob(pat) if p.is_file()}
    return sorted(str(p.relative_to(REPO)) for p in paths)


CONTROLS = json.loads((Path(__file__).with_name("controls_registered.json")).read_text())


def manifest(pub, ft, files):
    items = load(HB / "items.json")
    key = load(HB / "answer_key.json")
    C = []
    add = lambda case, check, path, criterion: C.append(dict(case=case, check=check, path=path, criterion=criterion))
    for c, crit in (("baseline", "frozen baseline is HEAD's ancestor, and is the registration commit's parent"),
                    ("upstream-main", "baseline is upstream main in the intake ref record"),
                    ("v2-tag", "v2 tag object and target match the intake record; target is the baseline's ancestor"),
                    ("v2-data", "items, key, blind files, next_ids, rekeyed and judge records are byte-identical at v2 and baseline"),
                    ("tree", "every tracked file outside research/ is identical to the baseline"),
                    ("canary", "canary GUID present in the README at baseline and in this package's README"),
                    ("digests", "every registered input matches registration/inputs.sha256"),
                    ("env", "Python 3.11.18, Spot 2.16.3, BuDDy 2.3 bundled with the pinned Spot package"),
                    ("no-ai", "no network or model client is importable or called in any stage"),
                    ("paper-identity", "paper title, id and headline counts agree with the repository"),
                    ("paper-tables", "paper result tables read and compared cell by cell")):
        add(f"A01-{c}", "A01", "independent", crit)
    for p in files:
        if p.endswith(".json"):
            add(f"A01-json:{p}", "A01", "independent", "strict JSON: no duplicate keys, no non-finite numbers")
    for k in ("items", "old", "created", "clear", "translate", "enumerate", "traces", "yes", "no", "depends", "questions"):
        add(f"A02-count-{k}", "A02", "independent", "equals the registered expected count")
    add("A02-set", "A02", "independent", "blind ids, key ids and item content are in exact one-to-one correspondence")
    for i in items:
        add(f"A02-item:{i['item_id']}", "A02", "independent", "unique; clears are readings 0..n-1 with their golds; equals rekeyed.json")
    for q in key:
        add(f"A02-q:{q}", "A02", "independent", "blind row, key row and item agree on sentence, propositions, reading, golds and trace")
    for i in items:
        for g in range(len(i["golds"])):
            s = f"{i['item_id']}#{g}"
            add(f"A03-gold:{s}", "A03", "independent", "reads under the documented grammar; declared propositions only")
            add(f"A03-clear:{s}", "A03", "independent", "clear control's formula is the same formula as its reading's gold")
            add(f"A03-satvalid:{s}", "A03", "spot", "satisfiability and validity decided (diagnostic values recorded)")
            add(f"A03-clearspot:{s}", "A03", "spot", "clear control's formula is exactly equivalent to its reading's gold")
        for a in range(len(i["golds"])):
            for b in range(a + 1, len(i["golds"])):
                add(f"A04-pair:{i['item_id']}#{a}-{b}", "A04", "spot+independent",
                    "both implication directions decided; stored relation matches; not equivalent; every non-implication has a "
                    "word confirmed by the independent evaluator")
    for c, crit in (("weaker-89", "89 of 97 items have a strictly weaker pair"), ("pairs", "416 pairs: 248 nested, 168 incomparable, 0 equivalent"),
                    ("disjoint", "0 pairs are disjoint and all 97 items have an active trace satisfying every reading"),
                    ("shapes", "shape counts 53 chain, 11 bounded, 2 strongest-only, 8 weakest-only, 15 branching, 8 cross-cutting"),
                    ("doc", "interpretation_relations.json carries the same relation for every pair")):
        add(f"A04-{c}", "A04", "spot", crit)
    for i in items:
        for n, t in enumerate(i["traces"]):
            s = f"{i['item_id']}@{n}"
            add(f"A05-corr:{s}", "A05", "independent", "visible steps and machine word denote the same infinite word")
            for g in range(len(i["golds"])):
                add(f"A05-acc:{s}#{g}", "A05", "independent", "derived acceptance equals the stored bit")
                add(f"A05-spot:{s}#{g}", "A05", "spot", "Spot intersection verdict equals the independent verdict")
    for q, r in key.items():
        if q[0] == "q":
            add(f"A05-label:{q}", "A05", "independent", "yes/no/depends derived from the acceptance vector equals the item and key labels")
    for r in ALL_RUNS:
        for t in ("translate", "enumerate", "traces"):
            add(f"A06-extract:{r}:{t}", "A06", "independent", "answers re-extracted from raw replies equal the committed prediction file")
        add(f"A06-upstream:{r}", "A06", "upstream", "upstream scorer's report equals the independent report")
    for m in MODELS:
        add(f"A06-consistency:{m}", "A06", "upstream", "upstream consistency replay writes the committed consistency.json content")
    add("A06-classify", "A06", "spot", "every distinct prediction/gold comparison decided; no timeout or solver error")
    add("A06-cert-ineq", "A06", "independent", "every inequivalent prediction/gold pair is separated by a word the independent evaluator confirms")
    add("A06-cert-eq", "A06", "independent", "no battery word separates a pair Spot reports equivalent (bounded falsification, not proof)")
    for p in pub:
        add(p["case"], "A06", "independent+spot", "recomputed value equals the published value at the published precision")
    for c in ft["cells"]:
        add(c["case"], "A06", "independent", "recomputed from committed fine-tune predictions")
    for c in CONTROLS:
        add(c["id"], c["check"], c["path"], c["expect"])
    add("A08-complete", "A08", "independent", "every registered case has exactly one status and no unregistered case appears")
    add("A08-canonical", "A08", "independent", "no tracked upstream file changed during the run")
    add("A08-second-host", "A08", "external", "fresh replay on a second host by an independent operator")
    ids = [c["case"] for c in C]
    assert len(ids) == len(set(ids)), "duplicate case ids"
    return C


def main():
    pub, ft, files = published(), finetune(), inputs()
    dump(dict(published=pub, finetune=ft), REG / "published.json")
    (REG / "inputs.sha256").write_text("".join(f"{sha256(REPO / f)}  {f}\n" for f in files))
    ff = []
    for f in ("items.json", "answer_key.json"):
        blob = subprocess.run(["git", "-C", str(REPO), "rev-parse", f"{FF_KEY}:hard_benchmark/{f}"], capture_output=True, text=True, check=True)
        ff.append(dict(commit=FF_KEY, path=f"hard_benchmark/{f}", blob=blob.stdout.strip()))
    dump(ff, REG / "formula_first_inputs.json")
    cases = manifest(pub, ft, files)
    with open(REG / "case_manifest.jsonl", "w") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")
    by = {}
    for c in cases:
        by[c["check"]] = by.get(c["check"], 0) + 1
    print(f"{len(files)} inputs, {len(pub)} published cells, {len(ft['cells'])} fine-tune cells, {len(cases)} cases: {by}")


if __name__ == "__main__":
    main()
