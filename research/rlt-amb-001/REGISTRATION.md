# RLT-AMB-001 — Ambiguity and reciprocal verification
**Registration v1 | 2026-12-24 | REGISTERED, NOT EXECUTED**

## Source and question
- Liu & Ni, *Ambiguity Is Not Difficulty: Benchmarking Ambiguous Natural-Language-to-LTL Translation*, [arXiv:2612.36541v1](https://arxiv.org/abs/2612.36541v1).
- Upstream: https://github.com/murpyl/ambiguity-in-nl2tl
- Fork: https://github.com/thinkthoughts/ambiguity-in-nl2tl
- Frozen fork baseline: `b265bd3a7ee810e60b3abb8e824d1a5ea069dcc3` (main at intake). Confirm upstream ancestry and match the paper's v2 tag when accessible; do not silently substitute tags or later commits.
- Research question: which benchmark claims can be independently checked using frozen inputs, explicit infinite-trace semantics, and no model inference, and which require additional human correspondence evidence?

The reported benchmark has 97 ambiguous items (58 old, 39 created), 294 clear controls, 391 translation questions, 97 enumeration questions, and 390 trace questions (97 yes, 97 no, 196 depends). These are registered **expected counts**, not independently measured results. The paper's ambiguity-recognition metric is trace classification (especially `depends` accuracy); it is not synonymous with exhaustive enumeration or fidelity to author intent.

## Roadmap and gates
| Stage | Purpose | Required deliverable |
|---|---|---|
| 001A | Frozen benchmark replay and independent trace semantics | Per-case inventory, two evaluators, scorer replay, negative controls, sealed evidence |
| 001B | Statement/reading correspondence | Predeclared review rubric, blind reviewer records, reconciled human judgments, counterexamples |
| 001C | Formal adequacy/ambiguity gate | Independent finite lasso evaluator certificate or mechanization; vacuity, weak/strong and unclear-requirement controls |
| 001D | RLT-RV integration and independent host acceptance | Versioned checks, provenance and reconciliation contract; fresh-host replay |

001A is the immediate scope. 001B–D require separate registrations before execution. No model training, paid APIs, new model queries, or re-keying in 001A. Honor the repository's benchmark canary and no-training instructions. Do not publish raw benchmark answers in outreach.

## 001A — preregistered controls
Use `hard_benchmark/items.json`, `answer_key.json`, `blind/{translate,enumerate,traces}.json`, `rekeyed.json`, `runs/`, `results.md`, and `finetune/RESULTS.md` at frozen revision. Inspect file availability; do not assume every reported run is committed. Review `ltl.py`, `ltl_equiv.py`, `hard_benchmark/benchmark.py` and the documented precedence. Capture exact Python/Spot/BuDDy versions and hashes or reproducible package locks. No installs from ambiguous PyPI packages named spot. A provenance manifest must contain SHA-256 for each consumed file, baseline commit, package provenance, and command outcomes.

| ID | Check | Registered criterion |
|---|---|---|
| A01 | Intake | Clean pinned checkout, strict JSON parsing (including duplicate keys), source/data digests; capture exact expected and observed inventories. |
| A02 | Identity | Unique item/question IDs; exact bijection of blind questions and keys, correct proposition maps, NL, trace, kind, reading indexing and gold mapping; counts and class totals as above. No silent dropping of rows. |
| A03 | Formula validity | Parse every gold/clear formula, verify all atoms declared, every clear references its corresponding gold semantically; record satisfiability, validity and unused propositions as separate diagnostics. |
| A04 | Reading relations | Recompute all within-item pairwise equivalence and implication directions using Spot and compare stored relation labels. Each gold pair must be distinct; verify documented 89/97 items with a strictly weaker pair. Record any counterexample; do not infer semantic equivalence from finite enumeration. |
| A05 | Independent lasso semantics | Independently parse human-readable concrete steps into total Boolean valuations; parse the stored Spot word independently where supported and compare the ultimately periodic traces (not merely text). Evaluate every gold on every depicted lasso without Spot, upstream AST/parser, or upstream trace labels. Compare ordered acceptance vector and derived yes/all, no/none, depends/mixed label to keys and Spot intersection replay. Empty cycle, undefined atom, duplicate step index, malformed word, or non-concrete word is rejected or explicitly unsupported. |
| A06 | Frozen scoring | Recover predictions from stored raw replies where available in isolated scratch; independently join by ID, classify responses, apply creator exclusions (Astra 72, Fable 65 items), recalculate per-run numerators/denominators, exact-set and all-golds-found separately, precision/recall and class-balanced trace accuracy using documented rounding. Reproduce published three-run and ten-run aggregate results only where inputs are present; distinguish reported, reproduced and blocked. Fine-tuned reported metrics are separately scoped to accessible artifacts. |
| A07 | Adversarial gate | Execute registered controls below against both original and independent check paths, preserving expected rejection versus observed behavior. |
| A08 | Evidence seal | No in-place rebuild of canonical data. Record commands, stdout/stderr, exit codes, timeouts, all case IDs and statuses; seal an ordered manifest and archive. Fresh replay on a second host is a distinct gate, not implied by a local PASS. |

A05 implementation contract: parse source LTL with an independently implemented parser honoring registered precedence, including X^n and M where supported. Cross-check AST shapes on hand-derived controls. Use a directed finite successor graph for prefix+nonempty loop; every node has exactly one successor. Evaluate atoms, Boolean connectives and X pointwise; F and U use least fixed points, G and R greatest fixed points, W = U or G(left), M = negation of dual W (not-left W not-right). Fixed points converge on a finite set; compare position zero. This proves the value on a supplied periodic word, not completeness over every infinite execution or adequacy of natural-language readings. For pairwise exact implication/equivalence, retain Spot as separate automata evidence; bounded searches alone are not exact proofs.

A07 controls (synthetic; expectations registered before any execution):
- P01 equal equivalent syntactic forms (a -> b vs !a | b): same meaning.
- P02 F b vs X F b: lasso with b only initially separates.
- P03 a U b vs a W b: a true forever, b false forever separates.
- P04 a R b vs a M b: b true forever, a false forever separates.
- P05 GF a vs FG a: alternating a/!a separates; test one-step cycles and nonempty prefix.
- P06 X^2 a and X X a agree; nested unary/binary precedence controls and both temporal implication directions.
- P07 all/some/none acceptance vectors map to yes/depends/no; distinguish satisfying a weakened formula from satisfying stronger alternatives.
- N01 flip one trace acceptance bit or label: corresponding semantic gate must reject.
- N02 edit visible trace but keep machine word, and reverse: correspondence gate must reject.
- N03 alter proposition meaning or key NL on one side only: identity/correspondence gate must reject; changing both sides cannot be detected by equality alone.
- N04 duplicate/missing/unknown item or question ID, wrong reading index, contradictory or equivalent duplicate golds: reject structural/semantic inconsistency.
- N05 invalid syntax, unknown atom, nonempty prefix with empty cycle, bad step indexing: reject.
- N06 missing task file, duplicate/conflicting prediction ID, unexpected ID, creator-filter mismatch: distinguish scorer contract from stricter evidence-completeness gate; no unsupported PASS.
- N07 always answer depends: 100% depends accuracy but 1/3 theoretical balanced accuracy when all labels present (apply documented rounding). Always select weakest reading: may score translate but cannot thereby earn exact enumeration or trace recognition.
- N08 all golds plus an extra inequivalent formula: all-golds-found succeeds, exact-set fails. Equivalent duplicates: explicitly report whether set semantics deduplicate and whether the prompt's distinct-once instruction is separately enforced.
- N09 tamper with sealed input/output bytes, substitute stale scores, or change expected case list: acceptance must fail integrity/completeness gate.

Upstream hypotheses, not findings: `question()` documents proposition tables as outside its ID identity; test whether a changed proposition meaning can preserve an ID while the prompt changes, and whether replay records bind the exact prompt. `score()` builds a dictionary of predictions by ID; examine duplicate behavior and missing-task reporting. `finetune/RESULTS.md` contains multiple stage/metric summaries; tie any numeric comparison to exact checkpoint and task, and reconcile apparent differences only with evidence. Do not label design choices defects without reproducing and comparing the documented contract.

## Correspondence and adequacy boundary (later work)
Formal distinctions between judge-approved readings neither establish that each is a reasonable English interpretation nor that the set is exhaustive. Back-translation and Spot equivalence are conditional on the selected translations; judge agreement is evidence, not a proof of user intent. A later blind human review should sample by source, ambiguity family, number of readings, and repeated-error strata; include negatives (clear but difficult, under-specified, over-restrictive, vacuous). Register review sample and rubric before judging; preserve authors' decisions separately and reconcile disagreements. A clarification protocol should show a concrete distinguishing execution and require an explicit selection/clarification, not automatically choose the weakest or most frequent reading. The sorting example requires separate sortedness and input-output permutation preservation, plus the intended input and output types; it is illustrative, not an LTL benchmark claim.

## Acceptance and reporting policy
Status vocabulary: PASS (executed and matched declared criterion), FAIL (executed and contradicted), UNSUPPORTED (outside implementation scope), TIMEOUT, BLOCKED (prerequisite/evidence missing), NOT_RUN. A missing artifact, solver error, or partial test is not PASS. Each registered required case must have exactly one status; report counts and coverage with denominators. Do not promote checks that reuse upstream code into independent verification. Model-free scoring of cached predictions is not independent regeneration of model predictions, independent review of reading adequacy, or reproduction of fine-tuning. Fresh host replay by an independent operator with a sealed candidate and evidence is required for reciprocal verification acceptance.

## Immediate implementation instructions
Create implementation branch from this registration commit (or continue on the registration branch with distinct implementation commits). Keep upstream sources and datasets unchanged. Store all new code under `research/rlt-amb-001/001A/`. First pin toolchain and produce a run manifest; write the independent parser/evaluator and tests; then execute A01–A08 in clean copies. Stop before changing the benchmark or publishing findings upstream. Export a sealed review bundle with registered specification, exact source SHA, commands, result JSON, logs, SHA256SUMS and reproducible instructions. If Spot is unavailable, run independent supported controls, mark dependent checks BLOCKED and provide the exact installation requirement for a later VPS run.

Registration prepared by ChatGPT for thinkthoughts; no execution or result certification at registration.
