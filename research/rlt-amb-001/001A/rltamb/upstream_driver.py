"""Runs inside a scratch export of the baseline and calls the original upstream functions. Comparison evidence only."""
import json
import sys
from pathlib import Path

from hard_benchmark import benchmark as B
from ltl import ParseError, parse


def main(job_file, out_file):
    job = json.loads(Path(job_file).read_text())
    out = {"reports": {}, "trees": {}, "bad": {}, "undeclared": {}}
    for run, creator in job["runs"]:
        out["reports"][run] = B.score(B.HERE / "runs" / run, creator)[0]
        print("scored", run, flush=True)
    for f in job["formulas"]:
        try:
            out["trees"][f] = parse(f)
        except (ParseError, RecursionError):
            out["trees"][f] = None
    for f in job["bad"]:
        try:
            parse(f)
            out["bad"][f] = "accepted"
        except ParseError:
            out["bad"][f] = "rejected"
    for f in job["undeclared"]:
        out["undeclared"][f] = B.classify(f, ["a", "a & b"], {"a": "x", "b": "y"})
    row = job["row"]
    out["question"] = [B.question("t", row), B.question("t", dict(row, propositions={"a": "something else entirely"}))]
    Path(out_file).write_text(json.dumps(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
