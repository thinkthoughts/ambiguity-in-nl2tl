"""Independent LTL reader for the benchmark's documented syntax (precedence climbing over a binding-power table).

Documented contract, tightest first:  ! X F G (prefix; X^n is n nested X)  >  U R W M (right)  >  & &&  >  | ||
>  -> (right)  >  <->.  Atoms are [a-z_][A-Za-z0-9_]*.  `true` and `false` are not constants in this syntax: they
read as ordinary identifiers and are rejected later as undeclared.

Nodes are tuples: ("ap", name) | ("!", x) | (op, x) for X F G | (op, l, r) for & | -> <-> U R W M.
Written from the documented grammar; it shares no code with the upstream parser.
"""

INFIX = {  # symbol: (canonical, left binding power, right binding power)
    "<->": ("<->", 10, 11),
    "->": ("->", 21, 20),
    "|": ("|", 30, 31), "||": ("|", 30, 31),
    "&": ("&", 40, 41), "&&": ("&", 40, 41),
    "U": ("U", 51, 50), "R": ("R", 51, 50), "W": ("W", 51, 50), "M": ("M", 51, 50),
}
PREFIX = "!XFG"
SYMBOLS = ("<->", "->", "&&", "||", "&", "|", "!", "(", ")", "^")
LOWER = set("abcdefghijklmnopqrstuvwxyz_")
WORD = LOWER | set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
MAX_POWER = 4096


class LTLSyntaxError(ValueError):
    pass


def lex(text):
    if not isinstance(text, str):
        raise LTLSyntaxError(f"formula is {type(text).__name__}, not text")
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c in LOWER:
            j = i
            while j < len(text) and text[j] in WORD:
                j += 1
            out.append(("ap", text[i:j]))
            i = j
        elif c in "XFGURWM":
            out.append(("op", c))
            i += 1
        elif c in "0123456789":
            j = i
            while j < len(text) and text[j] in "0123456789":
                j += 1
            out.append(("num", text[i:j]))
            i = j
        else:
            for s in SYMBOLS:
                if text.startswith(s, i):
                    out.append(("op", s))
                    i += len(s)
                    break
            else:
                raise LTLSyntaxError(f"unexpected character {c!r} at {i}")
    return out


def read(text):
    toks = lex(text)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else ("end", "")

    def take():
        nonlocal pos
        t = peek()
        pos += 1
        return t

    def operand():
        kind, v = take()
        if kind == "ap":
            return ("ap", v)
        if kind == "op" and v == "(":
            inner = climb(0)
            if take() != ("op", ")"):
                raise LTLSyntaxError("missing ')'")
            return inner
        if kind == "op" and v in PREFIX:
            n = 1
            if v == "X" and peek() == ("op", "^"):
                take()
                kind, digits = take()
                if kind != "num":
                    raise LTLSyntaxError("X^ needs a number")
                n = int(digits)
                if n > MAX_POWER:
                    raise LTLSyntaxError("X^n power out of supported range")
            node = operand()
            for _ in range(n):
                node = (v, node)
            return node
        raise LTLSyntaxError(f"expected an operand, found {v or 'end of input'!r}")

    def climb(floor):
        left = operand()
        while True:
            kind, v = peek()
            if kind != "op" or v not in INFIX or INFIX[v][1] < floor:
                return left
            name, _, right_power = INFIX[v]
            take()
            left = (name, left, climb(right_power))

    try:
        node = climb(0)
    except RecursionError as e:
        raise LTLSyntaxError("nesting too deep") from e
    if pos != len(toks):
        raise LTLSyntaxError(f"trailing input from {peek()[1]!r}")
    return node


def aps(node):
    out, stack = set(), [node]
    while stack:
        n = stack.pop()
        if n[0] == "ap":
            out.add(n[1])
        else:
            stack.extend(n[1:])
    return out


def show(n):
    """Fully parenthesised text with quoted atoms: valid Spot infix syntax, and unambiguous for people."""
    if n[0] == "ap":
        return f'"{n[1]}"'
    if len(n) == 2:
        return f"{n[0]}({show(n[1])})"
    return f"({show(n[1])} {n[0]} {show(n[2])})"


def read_declared(text, declared):
    """Read a formula and reject any atom outside the declared propositions."""
    node = read(text)
    extra = aps(node) - set(declared)
    if extra:
        raise LTLSyntaxError(f"undeclared propositions {sorted(extra)}")
    return node
