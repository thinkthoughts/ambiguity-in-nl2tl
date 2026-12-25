"""LTL on ultimately periodic words by fixed points on the finite successor graph (registered A05 contract).

A lasso is (states, loop): a tuple of frozensets of true propositions and the index the last position returns to.
Each position has exactly one successor. Sets of positions are integer bit masks. U and F are least fixed points,
R and G greatest; W = U or G(left); M = !( !left W !right ). The verdict is the value at position 0.
This decides one supplied word exactly. It says nothing about words that were not supplied.
"""
import random


class LassoError(ValueError):
    pass


def make(prefix, cycle):
    prefix, cycle = [frozenset(s) for s in prefix], [frozenset(s) for s in cycle]
    if not cycle:
        raise LassoError("empty cycle: not an infinite word")
    return tuple(prefix + cycle), len(prefix)


def canonical(lasso):
    """Shortest prefix and primitive cycle: equal results exactly when the infinite words are equal."""
    states, loop = lasso
    pre, cyc = list(states[:loop]), list(states[loop:])
    for d in range(1, len(cyc) + 1):
        if len(cyc) % d == 0 and cyc == cyc[:d] * (len(cyc) // d):
            cyc = cyc[:d]
            break
    while pre and pre[-1] == cyc[-1]:
        cyc = [cyc[-1]] + cyc[:-1]
        pre.pop()
    return tuple(pre + cyc), len(pre)


def table(node, lasso, memo=None):
    """Bit mask of the positions where node holds."""
    states, loop = lasso
    n, full = len(states), (1 << len(states)) - 1
    memo = {} if memo is None else memo

    def nxt(s):  # positions whose unique successor lies in s
        return (s >> 1) | (((s >> loop) & 1) << (n - 1))

    def least(step):
        s = 0
        while (t := step(s)) != s:
            s = t
        return s

    def greatest(step):
        s = full
        while (t := step(s)) != s:
            s = t
        return s

    def until(a, b):
        return least(lambda s: b | (a & nxt(s)))

    def always(a):
        return greatest(lambda s: a & nxt(s))

    def weak(a, b):
        return until(a, b) | always(a)

    def go(f):
        if f in memo:
            return memo[f]
        op = f[0]
        if op == "ap":
            v = sum(1 << i for i, s in enumerate(states) if f[1] in s)
        elif op == "!":
            v = full & ~go(f[1])
        elif op == "X":
            v = nxt(go(f[1]))
        elif op == "F":
            v = until(full, go(f[1]))
        elif op == "G":
            v = always(go(f[1]))
        else:
            a, b = go(f[1]), go(f[2])
            if op == "&":
                v = a & b
            elif op == "|":
                v = a | b
            elif op == "->":
                v = (full & ~a) | b
            elif op == "<->":
                v = full & ~(a ^ b)
            elif op == "U":
                v = until(a, b)
            elif op == "W":
                v = weak(a, b)
            elif op == "R":
                v = greatest(lambda s: b & (a | nxt(s)))
            elif op == "M":
                v = full & ~weak(full & ~a, full & ~b)
            else:
                raise ValueError(f"unknown operator {op}")
        memo[f] = v
        return v

    return go(node)


def holds(node, lasso, memo=None):
    return bool(table(node, lasso, memo) & 1)


def label(accepts):
    if not accepts:
        raise ValueError("no readings")
    return "yes" if all(accepts) else "no" if not any(accepts) else "depends"


def battery(props, count=160, seed="RLT-AMB-001A"):
    """Deterministic words for bounded falsification only. Agreement here is never a proof of equivalence."""
    props = sorted(props)
    rng = random.Random(f"{seed}:{','.join(props)}")
    out = [make([], [()]), make([], [props])]
    for p in props:
        out += [make([], [[p]]), make([[p]], [()]), make([()], [[p]]), make([], [[p], ()]), make([props], [[p]])]
    while len(out) < count:
        density = rng.choice((0.2, 0.5, 0.8))
        step = lambda: [p for p in props if rng.random() < density]
        out.append(make([step() for _ in range(rng.randrange(4))], [step() for _ in range(1 + rng.randrange(3))]))
    return out


def trigger_vacuous(node, lasso):
    """True when the formula has implications and no implication antecedent holds at any position."""
    ants, stack, memo = [], [node], {}
    while stack:
        f = stack.pop()
        if f[0] == "->":
            ants.append(f[1])
        if f[0] != "ap":
            stack.extend(f[1:])
    return bool(ants) and not any(table(a, lasso, memo) for a in ants)
