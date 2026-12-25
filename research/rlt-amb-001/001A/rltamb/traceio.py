"""Two separate readers for the two stored spellings of a trace: the visible step list and the machine word."""
import itertools
import re

from .lasso import LassoError, make
from .ltlind import LTLSyntaxError, read

LOOP = re.compile(r"then repeat forever \[([^\[\]]*)\]")
STEP = re.compile(r"step (0|[1-9][0-9]*): (.+)")


def visible(text, props):
    """`step 0: a, b; then repeat forever [step 1: (none)]` -> lasso. Steps must count up from 0 without gaps."""
    m = LOOP.search(text)
    if not m or m.end() != len(text) or len(LOOP.findall(text)) != 1:
        raise LassoError("no single trailing 'then repeat forever [...]' block")
    head = text[:m.start()]
    if head and not head.endswith("; "):
        raise LassoError("malformed separator before the loop")
    parts = [head[:-2].split("; ") if head else [], m.group(1).split("; ") if m.group(1).strip() else []]
    index, out = 0, []
    for part in parts:
        states = []
        for raw in part:
            s = STEP.fullmatch(raw)
            if not s:
                raise LassoError(f"malformed step {raw!r}")
            if int(s.group(1)) != index:
                raise LassoError(f"step index {s.group(1)} where {index} was expected")
            index += 1
            names = [] if s.group(2) == "(none)" else s.group(2).split(", ")
            if len(set(names)) != len(names):
                raise LassoError(f"repeated proposition in {raw!r}")
            unknown = set(names) - set(props)
            if unknown:
                raise LassoError(f"undeclared propositions {sorted(unknown)}")
            states.append(names)
        out.append(states)
    return make(*out)


def _split_word(text):
    m = re.fullmatch(r"\s*(?:(.*);)?\s*cycle\{([^{}]*)\}\s*", text, re.S)
    if not m:
        raise LassoError("not of the form 'letter; ...; cycle{letter; ...}'")
    pre = m.group(1).split(";") if m.group(1) is not None else []
    cyc = m.group(2).split(";") if m.group(2).strip() else []
    return pre, cyc


def machine(text, props):
    """Stored word, concrete only: each letter must be one conjunction fixing every declared proposition once."""
    def letter(raw):
        seen = {}
        for lit in raw.split("&"):
            lit = lit.strip()
            neg = lit.startswith("!")
            name = lit[1:].strip() if neg else lit
            name = name.strip('"')
            if name not in props:
                raise LassoError(f"undeclared or malformed literal {lit!r}")
            if name in seen:
                raise LassoError(f"proposition {name!r} fixed twice")
            seen[name] = not neg
        if set(seen) != set(props):
            raise LassoError(f"non-concrete letter: {sorted(set(props) - set(seen))} left open")
        return [p for p, on in seen.items() if on]
    pre, cyc = _split_word(text)
    return make([letter(x) for x in pre], [letter(x) for x in cyc])


def witness(text):
    """A solver's word with symbolic letters: picks one concrete valuation per letter (fewest true propositions)."""
    def letter(raw):
        raw = raw.strip()
        if raw == "1":
            return []
        try:
            node = read(raw.replace('"', ""))
        except LTLSyntaxError as e:
            raise LassoError(str(e)) from e
        names, stack = set(), [node]
        while stack:
            f = stack.pop()
            if f[0] == "ap":
                names.add(f[1])
            elif f[0] in ("!", "&", "|"):
                stack.extend(f[1:])
            else:
                raise LassoError("temporal operator inside a letter")
        def val(f, on):
            if f[0] == "ap":
                return f[1] in on
            if f[0] == "!":
                return not val(f[1], on)
            return val(f[1], on) and val(f[2], on) if f[0] == "&" else val(f[1], on) or val(f[2], on)
        for k in range(len(names) + 1):
            for on in itertools.combinations(sorted(names), k):
                if val(node, on):
                    return list(on)
        raise LassoError("unsatisfiable letter")
    pre, cyc = _split_word(text)
    return make([letter(x) for x in pre], [letter(x) for x in cyc])


def spell(lasso, props):
    """Render a lasso in the benchmark's visible format."""
    states, loop = lasso
    s = [f"step {i}: " + (", ".join(p for p in props if p in st) or "(none)") for i, st in enumerate(states)]
    return "; ".join(s[:loop] + [f"then repeat forever [{'; '.join(s[loop:])}]"])
