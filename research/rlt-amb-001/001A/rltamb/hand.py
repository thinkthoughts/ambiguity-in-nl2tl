"""Hand-derived values (one entry corrected after a development run; see REPORT.md, implementation corrections). Used by the control stage and by the unit tests."""
A, B, C = ("ap", "a"), ("ap", "b"), ("ap", "c")
TREES = {
    "X^2 a": ("X", ("X", A)), "XX a": ("X", ("X", A)), "X X a": ("X", ("X", A)), "X^0 a": A,
    "GFa": ("G", ("F", A)), "!a U b": ("U", ("!", A), B), "X a U b": ("U", ("X", A), B), "G a W b": ("W", ("G", A), B),
    "a U b U c": ("U", A, ("U", B, C)), "a W b R c": ("W", A, ("R", B, C)), "a & b U c": ("&", A, ("U", B, C)),
    "a U b & c": ("&", ("U", A, B), C), "a | b & c": ("|", A, ("&", B, C)), "a & b | c": ("|", ("&", A, B), C),
    "a -> b -> c": ("->", A, ("->", B, C)), "a | b -> c": ("->", ("|", A, B), C), "a <-> b -> c": ("<->", A, ("->", B, C)),
    "a -> b <-> c": ("<->", ("->", A, B), C), "a <-> b <-> c": ("<->", ("<->", A, B), C), "a && b || c": ("|", ("&", A, B), C),
    "!X!a": ("!", ("X", ("!", A))), "G(a -> F b)": ("G", ("->", A, ("F", B))), "a M b M c": ("M", A, ("M", B, C)),
    "(a U b) U c": ("U", ("U", A, B), C), "F a & b": ("&", ("F", A), B), "a_1 U _b2": ("U", ("ap", "a_1"), ("ap", "_b2")),
    "aUb": ("ap", "aUb"),
}
BAD = ["", "a &", "& a", "(a", "a)", "a b", "a U", "U a", "a X b", "X^ a", "X^a b", "F^2 a", "a => b", "a <- b", "1", "0 U a", "A", "a # b",
       "G", "!", "()", "a & & b", "a <-> ", "a ? b", "[] a", "a;b"]
UNDECLARED = ["true", "false", "true U a", "G(a -> true)", "z", "a & z", "F(aa)"]
# word: (prefix, cycle); formula: value at step 0
VALUES = [
    (([], ["a", ""]), {"G F a": 1, "F G a": 0, "a": 1, "X a": 0, "X X a": 1, "G(a -> X !a)": 1}),
    (([], ["a"]), {"G F a": 1, "F G a": 1, "a W b": 1, "a U b": 0, "G a": 1, "b R a": 1, "b M a": 0}),
    (([], [""]), {"G F a": 0, "F G a": 0, "F a": 0, "G !a": 1, "G(a -> b)": 1, "a W b": 0}),
    ((["b"], [""]), {"F b": 1, "X F b": 0, "a U b": 1, "a W b": 1, "G F b": 0}),
    (([], ["b"]), {"a R b": 1, "a M b": 0, "a U b": 1, "G b": 1}),
    ((["", "a"], ["b"]), {"F a": 1, "X a": 1, "F G b": 1, "G F a": 0, "!b U a": 1, "a U b": 0, "X(a U b)": 1, "X(a R b)": 0}),
    ((["b", "ab"], [""]), {"a R b": 1, "a M b": 1, "b U a": 1, "b W a": 1, "G b": 0, "a | b": 1, "a <-> b": 0, "X(a <-> b)": 1}),
    ((["a", "a"], ["", "b"]), {"a U b": 0, "a W b": 0, "a U X b": 1, "F b": 1, "a U !a": 1, "X X X b": 1, "X^4 b": 0, "G F b": 1}),
]
LASSO_BAD = {
    "empty cycle": ("step 0: a; then repeat forever []", "a; cycle{}"),
    "skipped index": ("step 0: a; then repeat forever [step 2: a]", None),
    "repeated index": ("step 0: a; step 0: a; then repeat forever [step 1: a]", None),
    "reordered index": ("step 1: a; step 0: a; then repeat forever [step 2: a]", None),
    "starts at one": ("step 1: a; then repeat forever [step 2: a]", None),
    "repeated proposition": ("then repeat forever [step 0: a, a]", "cycle{a & a}"),
    "undeclared": ("then repeat forever [step 0: z]", "cycle{a & z}"),
    "no loop": ("step 0: a", "a"),
    "two loops": ("then repeat forever [step 0: a]then repeat forever [step 1: a]", "cycle{a}cycle{a}"),
    "text after loop": ("then repeat forever [step 0: a] end", "cycle{a} a"),
    "open letter": (None, "cycle{1}"), "disjunction": (None, "cycle{a | b}"), "partial letter": (None, "cycle{a}"),
    "empty letter": (None, "a & b;; cycle{a & b}"), "blank step": ("then repeat forever [step 0: ]", "cycle{ & }"),
}
