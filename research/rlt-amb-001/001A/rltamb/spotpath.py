"""Spot decisions in worker processes with a hard time limit. Formulas arrive as text and are read by ltlind."""
import multiprocessing as mp
import os
import time
from collections import deque
from multiprocessing.connection import wait

LIMIT = float(os.environ.get("RLTAMB_TASK_TIMEOUT", "120"))


def _worker(conn):
    from functools import lru_cache

    import spot

    from .ltlind import read, show

    @lru_cache(maxsize=None)
    def fm(text):
        return spot.formula(show(read(text)))

    @lru_cache(maxsize=20000)
    def aut(text, negated=False):
        return spot.translate(spot.formula.Not(fm(text)) if negated else fm(text), "low")

    def implies(a, b):
        w = spot.translate(spot.formula.And([fm(a), spot.formula.Not(fm(b))]), "low").accepting_word()
        return None if w is None else str(w)

    def run(kind, *a):
        if kind == "implies":            # word in a but not b, or None
            return implies(*a)
        if kind == "both":               # (word in a not b, word in b not a)
            return [implies(a[0], a[1]), implies(a[1], a[0])]
        if kind == "both2":              # second route: emptiness of products with negations
            return [not aut(a[0]).intersects(aut(a[1], True)), not aut(a[1]).intersects(aut(a[0], True))]
        if kind == "satvalid":
            return [not aut(a[0]).is_empty(), aut(a[0], True).is_empty()]
        if kind == "accept":             # stored word against several formulas
            w = spot.parse_word(a[0]).as_automaton()
            return [w.intersects(aut(f)) for f in a[1]]
        if kind == "joint":              # some word satisfies all formulas and makes some proposition true
            some = spot.formula.F(spot.formula.Or([spot.formula.ap(p) for p in a[1]]))
            return not spot.translate(spot.formula.And([fm(f) for f in a[0]] + [some]), "low").is_empty()
        if kind == "sleep":              # used by the timeout test only
            time.sleep(a[0])
            return "awake"
        raise ValueError(kind)

    while True:
        job = conn.recv()
        if job is None:
            return
        try:
            conn.send(("ok", run(*job)))
        except Exception as e:  # reported, never swallowed
            conn.send(("error", f"{type(e).__name__}: {e}"[:300]))


def solve(jobs, workers=None, limit=LIMIT, progress=None):
    """{key: (kind, *args)} -> {key: ('ok', value) | ('timeout', None) | ('error', message)}. Every key is answered."""
    workers = min(workers or os.cpu_count() or 1, max(1, len(jobs)))
    ctx = mp.get_context("spawn")
    todo, out, live = deque(jobs.items()), {}, {}

    def start():
        here, there = ctx.Pipe()
        p = ctx.Process(target=_worker, args=(there,), daemon=True)
        p.start()
        there.close()
        live[here] = [p, None, 0.0]
        return here

    def feed(c):
        if todo:
            k, job = todo.popleft()
            live[c][1:] = [k, time.monotonic()]
            c.send(job)
        else:
            c.send(None)
            live.pop(c)[0].join()

    for _ in range(workers):
        feed(start())
    last = time.monotonic()
    while live:
        for c in wait(list(live), timeout=0.5):
            p, k, _ = live[c]
            try:
                out[k] = c.recv()
            except EOFError:
                out[k] = ("error", f"worker exited with code {p.exitcode}")
                live.pop(c)
                if todo:
                    feed(start())
                continue
            feed(c)
        now = time.monotonic()
        for c, (p, k, t0) in list(live.items()):
            if now - t0 > limit:
                p.kill()
                p.join()
                live.pop(c)
                out[k] = ("timeout", None)
                if todo:
                    feed(start())
        if progress and now - last > 30:
            print(f"    {progress}: {len(out)}/{len(jobs)}", flush=True)
            last = now
    if set(out) != set(jobs):
        raise RuntimeError("solver pool lost jobs")
    return out
