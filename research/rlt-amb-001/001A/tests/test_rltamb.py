"""Regression tests. python -I tests/test_rltamb.py   (Spot is needed only for SpotTests)"""
import ast
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rltamb import INDEPENDENT, gates, hand, isolation, lasso, ltlind, metrics, strictjson, traceio  # noqa: E402


class ParserTests(unittest.TestCase):
    def test_trees(self):
        for text, tree in hand.TREES.items():
            self.assertEqual(ltlind.read(text), tree, text)

    def test_rejects(self):
        for text in hand.BAD:
            with self.assertRaises(ltlind.LTLSyntaxError, msg=text):
                ltlind.read(text)
        for text in hand.UNDECLARED:
            with self.assertRaises(ltlind.LTLSyntaxError, msg=text):
                ltlind.read_declared(text, ["a", "b"])
        for other in (None, 3, ["a"]):
            with self.assertRaises(ltlind.LTLSyntaxError):
                ltlind.read(other)

    def test_show_round_trip(self):
        for text in hand.TREES:
            t = ltlind.read(text)
            self.assertEqual(ltlind.read(ltlind.show(t).replace('"', "")), t)


class LassoTests(unittest.TestCase):
    def test_hand_values(self):
        for (pre, cyc), fs in hand.VALUES:
            w = lasso.make([set(s) for s in pre], [set(s) for s in cyc])
            for f, v in fs.items():
                self.assertEqual(lasso.holds(ltlind.read(f), w), bool(v), (pre, cyc, f))

    def test_dualities_and_unfolding(self):
        same = [("a R b", "!(!a U !b)"), ("a W b", "(a U b) | G a"), ("a M b", "b U (a & b)"), ("F a", "!G !a"), ("a U b", "b | (a & X (a U b))"),
                ("a R b", "b & (a | X (a R b))"), ("a M b", "(a R b) & F a"), ("X (a U b)", "X a U X b")]
        for w in lasso.battery(["a", "b"], 400, "unit"):
            for f, g in same:
                self.assertEqual(lasso.holds(ltlind.read(f), w), lasso.holds(ltlind.read(g), w), (f, g, w))

    def test_unrolling_does_not_change_values(self):
        fs = [ltlind.read(f) for f in hand.TREES]
        for states, loop in lasso.battery(["a", "b", "c"], 120, "unroll"):
            pre, cyc = list(states[:loop]), list(states[loop:])
            for other in (lasso.make(pre + cyc, cyc), lasso.make(pre, cyc * 2), lasso.make(pre + cyc[:1], cyc[1:] + cyc[:1])):
                self.assertEqual(lasso.canonical(other), lasso.canonical((states, loop)))
                for f in fs:
                    self.assertEqual(lasso.holds(f, other), lasso.holds(f, (states, loop)))

    def test_labels(self):
        self.assertEqual([lasso.label(x) for x in ([True], [False], [True, False])], ["yes", "no", "depends"])
        with self.assertRaises(ValueError):
            lasso.label([])

    def test_vacuity(self):
        quiet, loud = lasso.make([], [()]), lasso.make([], [["a", "b"]])
        self.assertTrue(lasso.trigger_vacuous(ltlind.read("G(a -> b)"), quiet))
        self.assertFalse(lasso.trigger_vacuous(ltlind.read("G(a -> b)"), loud))
        self.assertFalse(lasso.trigger_vacuous(ltlind.read("G !a"), quiet))


class TraceTests(unittest.TestCase):
    def test_malformed(self):
        for name, (v, w) in hand.LASSO_BAD.items():
            if v is not None:
                with self.assertRaises(lasso.LassoError, msg=name):
                    traceio.visible(v, ["a", "b"])
            if w is not None:
                with self.assertRaises(lasso.LassoError, msg=name):
                    traceio.machine(w, ["a", "b"])

    def test_two_spellings(self):
        v = traceio.visible("step 0: a; step 1: a, b; then repeat forever [step 2: (none)]", ["a", "b"])
        m = traceio.machine("a & !b; a & b; cycle{!a & !b}", ["a", "b"])
        self.assertEqual(v, m)
        self.assertEqual(traceio.spell(v, ["a", "b"]), "step 0: a; step 1: a, b; then repeat forever [step 2: (none)]")

    def test_witness(self):
        w = traceio.witness("!a | b; 1; cycle{a & !b; (a & b) | (!a & !b)}")
        self.assertEqual(w, lasso.make([(), ()], [["a"], ()]))


class ScoringTests(unittest.TestCase):
    KEY = {"t1": dict(item_id="i", kind="ambiguous", golds=["x", "y"]), "t2": dict(item_id="i", kind="clear", reading=1, golds=["y"]),
           "e1": dict(item_id="i", golds=["x", "y"]), "q1": dict(item_id="i", label="yes"), "q3": dict(item_id="i", label="depends")}

    def go(self, q, a):
        return metrics.outcome(q, self.KEY[q], a, {"x": [0], "y": [1], "z": [], "yy": [1]}.get)

    def test_clear_needs_its_own_reading(self):
        self.assertTrue(self.go("t1", dict(formula="x"))["ok"])
        self.assertFalse(self.go("t2", dict(formula="x"))["ok"])
        self.assertTrue(self.go("t2", dict(formula="yy"))["ok"])

    def test_enumerate(self):
        r = self.go("e1", dict(formulas=["x", "y", "z"]))
        self.assertEqual((r["all"], r["ok"], r["recall"], r["precision"]), (True, False, 1, Fraction(2, 3)))
        r = self.go("e1", dict(formulas=["x", "y", "yy"]))
        self.assertEqual((r["ok"], r["repeated"]), (True, 1))
        r = self.go("e1", None)
        self.assertEqual((r["ok"], r["precision"]), (False, 0))
        r = self.go("e1", dict(formulas=["bad("]))
        self.assertEqual((r["extra"], r["invalid"]), (1, 1))

    def test_traces(self):
        self.assertTrue(self.go("q1", dict(answer=" YES "))["ok"])
        self.assertFalse(self.go("q1", None)["ok"])

    def test_extract(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "traces_01.txt").write_text('note\n{"id": "q1", "answer": "yes"},\n{"id": "q1", "answer": "no"}\n{"id": "q3", "answer"\n{"id": "q9", "answer": "no"}\n')
            a, n = metrics.extract(d, "traces", {"traces_01.txt": ["q1", "q2", "q3"], "traces_02.txt": ["q4"]})
        self.assertEqual(a["q1"]["answer"], "no")
        self.assertEqual((n["duplicates"], n["unexpected"], n["malformed"], n["absent_files"]),
                         ([["q1", "conflicting"]], ["q9"], ["traces_01.txt:4"], ["traces_02.txt"]))
        self.assertEqual(n["missing"], ["q2", "q3", "q4"])

    def test_rounding(self):
        self.assertEqual(metrics.pct(1, 3), 33.3)
        self.assertIsNone(metrics.pct(0, 0))
        self.assertEqual(metrics.aggregate([83.3, 84.7, 86.1])["mean"], "84.7")


class GateTests(unittest.TestCase):
    def test_strict_json(self):
        for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', "[1,]"):
            with self.assertRaises(strictjson.StrictJSONError):
                strictjson.loads(bad)

    def test_case_gate(self):
        ok = [dict(case="a", status="PASS"), dict(case="b", status="BLOCKED")]
        self.assertEqual(gates.case_gate(["a", "b"], ok), [])
        for bad in (ok[:1], ok + ok[:1], ok + [dict(case="c", status="PASS")], [dict(case="a", status="ok"), ok[1]]):
            self.assertTrue(gates.case_gate(["a", "b"], bad))

    def test_manifest_is_well_formed(self):
        ids = [json.loads(l)["case"] for f in ("case_manifest.jsonl", "addendum_001.jsonl")
               for l in (ROOT / "registration" / f).read_text().splitlines()]
        self.assertEqual((len(ids), len(set(ids))), (6954, 6954))


class IsolationTests(unittest.TestCase):
    def test_no_forbidden_imports_in_source(self):
        for m in INDEPENDENT:
            for node in ast.walk(ast.parse((ROOT / f"rltamb/{m}.py").read_text())):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                self.assertFalse({n.split(".")[0] for n in names} & isolation.FORBIDDEN, (m, names))

    def test_guard_blocks(self):
        code = f"import sys; sys.path.insert(0, {str(ROOT)!r})\nfrom rltamb import isolation; isolation.enforce()\n" \
               "for m in ('spot', 'ltl', 'ltl_equiv', 'hard_benchmark.benchmark'):\n" \
               "    try: __import__(m)\n    except ImportError as e: assert 'isolation' in str(e), e\n    else: raise SystemExit(m)\nprint('blocked')"
        p = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "blocked", p.stderr)


try:
    import spot
    HAVE_SPOT = hasattr(spot, "translate")
except ImportError:
    HAVE_SPOT = False


@unittest.skipUnless(HAVE_SPOT, "Spot is not installed")
class SpotTests(unittest.TestCase):
    def test_pool_answers_every_job_and_reports_timeouts_and_errors(self):
        from rltamb.spotpath import solve
        r = solve({1: ("both", "a U b", "a W b"), 2: ("sleep", 30), 3: ("nonsense",), 4: ("both", "F a", "!G !a"), 5: ("satvalid", "a | !a")},
                  workers=2, limit=8)
        self.assertEqual((r[1][0], r[1][1][0], r[2], r[3][0], r[4], r[5]),
                         ("ok", None, ("timeout", None), "error", ("ok", [None, None]), ("ok", [True, True])))
        self.assertIsNotNone(r[1][1][1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
