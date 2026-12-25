"""Independent scorer. Works from raw replies and a table of formula classes; exact fractions, documented rounding."""
import json
import re
from collections import Counter
from fractions import Fraction

LABELS = ("yes", "no", "depends")


def pct(a, b):
    """Documented rounding: one decimal, Python round of 100*a/b."""
    return round(100 * a / b, 1) if b else None


def extract(run_dir, task, batches):
    """Raw replies -> answers. batches: {file name: [question ids]}. Later lines win (the documented contract), and
    everything the contract drops silently is reported."""
    answers, note = {}, Counter()
    detail = {"missing": [], "unexpected": [], "duplicates": [], "wrong_file": [], "malformed": [], "absent_files": []}
    all_ids = {q for ids in batches.values() for q in ids}
    where = {q: f for f, ids in batches.items() for q in ids}
    for name in sorted(batches):
        path = run_dir / name
        if not path.exists():
            detail["absent_files"].append(name)
            continue
        for n, line in enumerate(path.read_text().splitlines(), 1):
            line = line.strip().strip(",")
            if not line:
                continue
            if not line.startswith("{"):
                note["other_lines"] += 1
                continue
            try:
                obj = json.loads(line)
                qid = obj["id"]
            except (ValueError, KeyError):
                detail["malformed"].append(f"{name}:{n}")
                continue
            if qid not in all_ids:
                detail["unexpected"].append(qid)
            elif where[qid] != name:
                detail["wrong_file"].append(f"{qid} in {name}")
            if qid in answers:
                detail["duplicates"].append([qid, "same" if answers[qid] == obj else "conflicting"])
            answers[qid] = obj
    extra_files = sorted(p.name for p in run_dir.glob(f"{task}_*.txt") if p.name not in batches)
    detail["missing"] = sorted(all_ids - set(answers))
    detail["unlisted_files"] = extra_files
    detail["other_lines"] = note["other_lines"]
    return answers, detail


def outcome(qid, row, ans, cls):
    """One question's result. cls(formula) -> set of matching gold indices, or None when the formula is invalid."""
    if row.get("label") is not None:
        got = str((ans or {}).get("answer", "")).strip().lower()
        return dict(ok=got == row["label"], given=got)
    if "kind" in row:
        c = cls((ans or {}).get("formula", ""))
        if c is not None and row["kind"] == "clear":  # a clear row accepts its own reading only
            c = [i for i in c if i == row["reading"]]
        return dict(ok=bool(c), invalid=c is None, hit=min(c) if c else None)
    fs = (ans or {}).get("formulas", [])
    cs = [cls(f) for f in fs]
    hits = [min(c) for c in cs if c]
    extra = sum(1 for c in cs if not c)
    n = len(row["golds"])
    return dict(ok=len(set(hits)) == n and extra == 0, all=len(set(hits)) == n, hits=sorted(set(hits)), extra=extra,
                n=n, listed=len(fs), invalid=sum(c is None for c in cs), repeated=len(hits) - len(set(hits)),
                recall=Fraction(len(set(hits)), n),
                precision=Fraction(len(set(hits)), len(set(hits)) + extra) if fs else Fraction(0))


def summarise(key, results, keep):
    """Metrics over the questions whose item passes keep(item_id)."""
    rows = {k: (key[k], results[k]) for k in key if keep(key[k]["item_id"])}
    out = {}
    count = lambda sel: (sum(r["ok"] for _, r in sel), len(sel))
    amb = [x for x in rows.values() if x[0].get("kind") == "ambiguous"]
    clr = [x for x in rows.values() if x[0].get("kind") == "clear"]
    if amb:
        per = {}
        for k, r in amb + clr:
            per.setdefault(k["item_id"], []).append(r["ok"])
        for name, (a, b) in (("t_amb", count(amb)), ("t_clear", count(clr)),
                             ("t_item", (sum(all(v) for v in per.values()), len(per)))):
            out[name] = dict(num=a, den=b, pct=pct(a, b))
    enum = [r for k, r in rows.values() if "kind" not in k and "label" not in k]
    if enum:
        n = len(enum)
        for name, f in (("e_exact", "ok"), ("e_all", "all")):
            a = sum(r[f] for r in enum)
            out[name] = dict(num=a, den=n, pct=pct(a, n))
        for name, f in (("e_recall", "recall"), ("e_prec", "precision")):
            total = sum((r[f] for r in enum), Fraction(0))
            out[name] = dict(num=str(total), den=n, pct=round(float(100 * total / n), 1))
    tr = [x for x in rows.values() if x[0].get("label")]
    if tr:
        for l in LABELS:
            a, b = count([x for x in tr if x[0]["label"] == l])
            out[f"q_{l}"] = dict(num=a, den=b, pct=pct(a, b))
        valid = [out[f"q_{l}"]["pct"] for l in LABELS if out[f"q_{l}"]["den"]]
        exact = [Fraction(100 * out[f"q_{l}"]["num"], out[f"q_{l}"]["den"]) for l in LABELS if out[f"q_{l}"]["den"]]
        out["q_bal"] = dict(pct=round(sum(valid) / len(valid), 1), exact=float(sum(exact) / len(exact)))
        a, b = count(tr)
        out["q_acc"] = dict(num=a, den=b, pct=pct(a, b))
    return out


def aggregate(values):
    """Documented aggregate: mean of the rounded per-run percentages, shown to one decimal, with min and max."""
    return dict(mean=f"{sum(values) / len(values):.1f}", min=min(values), max=max(values))


def batches_from_prompts(folder):
    """Question ids per batch file, read from the prompt text itself."""
    return {p.name: re.findall(r"^id: (\S+)$", p.read_text(), re.M) for p in sorted(folder.glob("*.txt"))}
