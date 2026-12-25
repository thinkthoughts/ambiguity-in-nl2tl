"""Independent structural and semantic gates over the benchmark. Each returns a list of violations (empty = accept)."""
import copy
from collections import Counter

from . import lasso, ltlind, traceio
from .strictjson import load

PREFIX = {"t": "translate", "e": "enumerate", "q": "traces"}
EXPECTED = {"items": 97, "old": 58, "created": 39, "clear": 294, "translate": 391, "enumerate": 97, "traces": 390,
            "yes": 97, "no": 97, "depends": 196, "questions": 878}


def bundle(hb):
    return dict(items=load(hb / "items.json"), key=load(hb / "answer_key.json"),
                blind={t: load(hb / f"blind/{t}.json") for t in PREFIX.values()}, rekeyed=load(hb / "rekeyed.json"))


def clone(b):
    return copy.deepcopy(b)


def counts(b):
    kinds = Counter(r.get("kind") for r in b["key"].values())
    labels = Counter(r.get("label") for r in b["key"].values())
    pre = Counter(k[0] for k in b["key"])
    return {"items": len(b["items"]), "old": sum(i["source"] != "created" for i in b["items"]),
            "created": sum(i["source"] == "created" for i in b["items"]), "clear": kinds["clear"],
            "translate": pre["t"], "enumerate": pre["e"], "traces": pre["q"], "yes": labels["yes"], "no": labels["no"],
            "depends": labels["depends"], "questions": len(b["key"])}


def count_gate(b):
    c = counts(b)
    return [f"count {k}: expected {v}, observed {c[k]}" for k, v in EXPECTED.items() if c[k] != v]


def item_gate(b):
    out, ids = {}, Counter(i["item_id"] for i in b["items"])
    rekeyed = {r["item_id"]: r for r in b["rekeyed"]}
    for item in b["items"]:
        v, n = [], len(item["golds"])
        if ids[item["item_id"]] != 1:
            v.append("duplicate item_id")
        if n < 2:
            v.append("fewer than two golds")
        if [c["reading"] for c in item["clears"]] != list(range(n)):
            v.append("clear readings are not exactly 0..n-1")
        for c in item["clears"]:
            if not 0 <= c["reading"] < n or item["golds"][c["reading"]] != c["gold"]:
                v.append(f"clear {c['reading']} does not carry its reading's gold")
        base = rekeyed.get(item["item_id"])
        if base is None or any(item.get(k) != base.get(k) for k in ("nl", "propositions", "golds", "clears", "source", "creator")):
            v.append("differs from rekeyed.json")
        if set(item["relations"]) != {f"{i}-{j}" for i in range(n) for j in range(i + 1, n)}:
            v.append("relation table does not cover every pair")
        if any(len(t["accepts"]) != n for t in item["traces"]):
            v.append("acceptance vector length differs from gold count")
        out[item["item_id"]] = v
    if set(rekeyed) != set(ids) or len(b["rekeyed"]) != len(rekeyed):
        out["*"] = ["items.json and rekeyed.json hold different item sets"]
    return out


def question_gate(b):
    """Blind row <-> key row <-> item, both ways. Returns {question id: violations}; '*' holds set-level violations."""
    out, whole = {}, []
    items = {i["item_id"]: i for i in b["items"]}
    seen = Counter()
    blind = {}
    for task, rows in b["blind"].items():
        for r in rows:
            seen[r["id"]] += 1
            blind[r["id"]] = (task, r)
    whole += [f"duplicate blind id {k}" for k, n in seen.items() if n > 1]
    whole += [f"blind id without key {k}" for k in blind if k not in b["key"]]
    used = {}
    for k, r in b["key"].items():
        v = []
        item = items.get(r["item_id"])
        task, row = blind.get(k, (None, None))
        if row is None:
            v.append("no blind question")
        if item is None:
            v.append("unknown item")
        if row is not None and item is not None:
            if PREFIX.get(k[0]) != task:
                v.append("id prefix does not match its task")
            if row["nl"] != r["nl"]:
                v.append("blind and key sentences differ")
            if row["propositions"] != item["propositions"] or list(row["propositions"]) != list(item["propositions"]):
                v.append("blind and item propositions differ")
            allowed = {"id", "nl", "propositions"} | ({"trace"} if task == "traces" else set())
            if set(row) != allowed:
                v.append(f"blind fields {sorted(set(row) ^ allowed)}")
            if task == "traces":
                hit = [i for i, t in enumerate(item["traces"]) if t["trace"] == r.get("trace")]
                if row.get("trace") != r.get("trace"):
                    v.append("blind and key traces differ")
                if len(hit) != 1:
                    v.append("trace does not map to exactly one item trace")
                elif item["traces"][hit[0]]["label"] != r.get("label"):
                    v.append("key and item labels differ")
                if r["nl"] != item["nl"]:
                    v.append("sentence differs from the item")
                slot = ("q", r["item_id"], r.get("trace"))
            elif task == "enumerate" or r.get("kind") == "ambiguous":
                if r["nl"] != item["nl"] or r["golds"] != item["golds"]:
                    v.append("sentence or golds differ from the item")
                slot = (k[0], r["item_id"], "ambiguous")
            elif r.get("kind") == "clear":
                g = r.get("reading")
                match = [c for c in item["clears"] if c["reading"] == g]
                if len(match) != 1 or not isinstance(g, int) or not 0 <= g < len(item["golds"]):
                    v.append("unknown reading index")
                elif match[0]["nl"] != r["nl"] or r["golds"] != [item["golds"][g]]:
                    v.append("clear sentence or gold differs from its reading")
                slot = ("t", r["item_id"], g)
            else:
                v.append("unknown kind")
                slot = None
            if slot is not None:
                if slot in used:
                    v.append(f"same content as {used[slot]}")
                used[slot] = k
        out[k] = v
    want = set()
    for i in b["items"]:
        want |= {("t", i["item_id"], "ambiguous"), ("e", i["item_id"], "ambiguous")}
        want |= {("t", i["item_id"], c["reading"]) for c in i["clears"]}
        want |= {("q", i["item_id"], t["trace"]) for t in i["traces"]}
    whole += [f"item content with no question: {s}" for s in sorted(want - set(used), key=str)]
    out["*"] = whole
    return out


def formula_gate(item):
    """Every gold and clear formula reads under the documented grammar with declared atoms only."""
    v = []
    for where, f in [(f"gold {i}", g) for i, g in enumerate(item["golds"])] + \
                    [(f"clear {c['reading']}", c["gold"]) for c in item["clears"]]:
        try:
            ltlind.read_declared(f, item["propositions"])
        except ltlind.LTLSyntaxError as e:
            v.append(f"{where}: {e}")
    return v


def trace_gate(item, t):
    """Visible steps = machine word (as infinite words); recomputed acceptance and label = stored ones."""
    v, props = [], item["propositions"]
    try:
        shown = traceio.visible(t["trace"], props)
    except lasso.LassoError as e:
        return [f"visible trace: {e}"]
    try:
        word = traceio.machine(t["word"], props)
        if lasso.canonical(word) != lasso.canonical(shown):
            v.append("visible trace and machine word are different infinite words")
    except lasso.LassoError as e:
        v.append(f"machine word: {e}")
    try:
        got = [lasso.holds(ltlind.read_declared(g, props), shown) for g in item["golds"]]
    except ltlind.LTLSyntaxError as e:
        return v + [f"gold: {e}"]
    if got != t["accepts"]:
        v.append(f"acceptance vector: derived {got}, stored {t['accepts']}")
    if lasso.label(got) != t["label"]:
        v.append(f"label: derived {lasso.label(got)}, stored {t['label']}")
    return v


def gold_pair_words(item):
    """For each gold pair, a separating word among the item's traces and the battery, or None."""
    props = item["propositions"]
    words = [traceio.visible(t["trace"], props) for t in item["traces"]] + lasso.battery(props)
    nodes = [ltlind.read_declared(g, props) for g in item["golds"]]
    table = [[lasso.holds(n, w) for w in words] for n in nodes]
    return {(i, j): next((words[k] for k in range(len(words)) if table[i][k] != table[j][k]), None)
            for i in range(len(nodes)) for j in range(i + 1, len(nodes))}


def full_gate(b):
    """All independent gates at once: flat violation list."""
    out = count_gate(b)
    for k, v in item_gate(b).items():
        out += [f"{k}: {x}" for x in v]
    for k, v in question_gate(b).items():
        out += [f"{k}: {x}" for x in v]
    for i in b["items"]:
        out += [f"{i['item_id']}: {x}" for x in formula_gate(i)]
        for n, t in enumerate(i["traces"]):
            out += [f"{i['item_id']}@{n}: {x}" for x in trace_gate(i, t)]
    return out


def strict_run_gate(pred, key, items, creator=None):
    """Evidence-completeness gate for a prediction set: {task: list of rows or None}. Stricter than the scoring contract."""
    v = []
    if creator is not None and creator not in {i.get("creator") for i in items}:
        v.append(f"creator filter {creator!r} matches no item")
    for p, task in PREFIX.items():
        rows = pred.get(task)
        if rows is None:
            v.append(f"{task}: file absent")
            continue
        want, seen = {k for k in key if k[0] == p}, {}
        for r in rows:
            if r["id"] in seen:
                v.append(f"{task}: duplicate {r['id']} ({'same' if seen[r['id']] == r else 'conflicting'})")
            seen[r["id"]] = r
        v += [f"{task}: unexpected id {k}" for k in sorted(set(seen) - want)]
        v += [f"{task}: missing {k}" for k in sorted(want - set(seen))]
    return v


def case_gate(manifest_ids, rows):
    """Exactly one valid status per registered case, and nothing else."""
    seen = Counter(r["case"] for r in rows)
    v = [f"case repeated: {k}" for k, n in seen.items() if n > 1]
    v += [f"case missing: {k}" for k in manifest_ids if k not in seen]
    known = set(manifest_ids)
    v += [f"case not registered: {k}" for k in seen if k not in known]
    ok = {"PASS", "FAIL", "UNSUPPORTED", "TIMEOUT", "BLOCKED", "NOT_RUN"}
    return v + [f"bad status: {r['case']}" for r in rows if r["status"] not in ok]


def seal_gate(root, sums):
    """SHA256SUMS text against files under root."""
    import hashlib
    v = []
    for line in sums.splitlines():
        h, name = line.split("  ", 1)
        p = root / name
        if not p.is_file():
            v.append(f"missing {name}")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != h:
            v.append(f"altered {name}")
    return v
