"""Paths, digests and the case recorder."""
import hashlib
import json
import os
import sys
from pathlib import Path

sys.setrecursionlimit(20000)
HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[2]
HB = REPO / "hard_benchmark"
REG = HERE / "registration"
OUT = Path(os.environ.get("RLTAMB_OUT", HERE / "evidence" / "results"))
SCRATCH = Path(os.environ.get("RLTAMB_SCRATCH", "/tmp/rltamb-scratch"))
WITNESSES = OUT.parent / "witnesses"  # solver example words: each is checked, but which word Spot picks depends on scheduling
BASELINE = "b265bd3a7ee810e60b3abb8e824d1a5ea069dcc3"
REGISTRATION = "4695c6f55d6e6017e3620cdd818dbc96e4a689a6"
V2_COMMIT = "47c4f8a7d057118d75413d0c3435f78636ec449a"
V2_TAG = "471a45087caf70a559b9b0ad47a69956a0eef8fb"
FF_KEY = "be0d87f8bcb8c03feb7d391106fae83b8bcdda83"
CANARY = "3b00c125-643d-4b25-935d-da234dc1968d"
STATUSES = ("PASS", "FAIL", "UNSUPPORTED", "TIMEOUT", "BLOCKED", "NOT_RUN")
TASKS = {"t": "translate", "e": "enumerate", "q": "traces"}

MODELS = {  # published name: (run folders, creator whose items are excluded)
    "Astra": (["astra", "astra/s02", "astra/s03"], "astra"),
    "Fable": (["fable", "fable/s02", "fable/s03"], "fable"),
    "Haiku 5.5": ([f"claude-haiku-5.5/s{i:02}" for i in range(1, 11)], None),
    "DeepSeek V4.1 Flash": ([f"deepseek-v4.1-flash/s{i:02}" for i in range(1, 11)], None),
    "GPT-5.6 Luna": ([f"gpt-5.6-luna/s{i:02}" for i in range(1, 11)], None),
    "Qwen 3.8 Flash": ([f"qwen3.8-flash/s{i:02}" for i in range(1, 11)], None),
}
FF_RUNS = {"Astra": "formula_first/astra", "Fable": "formula_first/fable", "Neon": "formula_first/neon"}
ALL_RUNS = [r for runs, _ in MODELS.values() for r in runs] + list(FF_RUNS.values())


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def dump(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=True) + "\n")


class Recorder:
    """Collects exactly one status per case and writes them as JSON lines."""

    def __init__(self, stage):
        self.stage, self.rows = stage, {}

    def add(self, case, status, detail=None):
        if status not in STATUSES:
            raise ValueError(status)
        if case in self.rows:
            raise ValueError(f"case recorded twice: {case}")
        self.rows[case] = dict(case=case, status=status, stage=self.stage, **({} if detail is None else {"detail": detail}))

    def check(self, case, ok, detail=None):
        self.add(case, "PASS" if ok else "FAIL", detail)
        return ok

    def save(self):
        d = SCRATCH / "stages"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{self.stage}.jsonl", "w") as f:
            for row in self.rows.values():
                f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        counts = {}
        for r in self.rows.values():
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(f"[{self.stage}] {len(self.rows)} cases: {counts}", flush=True)
        for r in self.rows.values():
            if r["status"] not in ("PASS",) and r["status"] != "BLOCKED":
                print("   ", r["status"], r["case"], json.dumps(r.get("detail"), ensure_ascii=False)[:400], flush=True)
