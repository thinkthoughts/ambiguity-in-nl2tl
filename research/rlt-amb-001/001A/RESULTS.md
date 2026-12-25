# RLT-AMB-001A results

Sealed run from a clean clone at commit `c5bccb2021aa30e4a9d9acefa872d4abd85050bf`: Python 3.11.18, Spot 2.16.3, BuDDy as bundled. All ten steps exited 0.
Regression tests: 22 of 22 passed. One status per case is in [`evidence/results/cases.jsonl`](evidence/results/cases.jsonl).

Status digest: `7b60cb68b2682b81da4f204d363e5cd353822dad0758335cc63a525105a6593f`

| Check | Cases | PASS | FAIL | BLOCKED | NOT_RUN |
|---|---:|---:|---:|---:|---:|
| A01 intake | 179 | 178 | 0 | 1 | 0 |
| A02 identity | 987 | 987 | 0 | 0 | 0 |
| A03 formulas | 1,176 | 1,176 | 0 | 0 | 0 |
| A04 reading relations | 421 | 421 | 0 | 0 | 0 |
| A05 infinite-word semantics | 3,496 | 3,496 | 0 | 0 | 0 |
| A06 scoring | 619 | 457 | 2 | 160 | 0 |
| A07 adversarial controls | 56 | 56 | 0 | 0 | 0 |
| ADD additional controls | 17 | 13 | 4 | 0 | 0 |
| A08 seal | 3 | 2 | 0 | 0 | 1 |
| **Total** | **6,954** | **6,786** | **6** | **161** | **1** |

`UNSUPPORTED` 0, `TIMEOUT` 0.

- `FAIL`: A06-T4-r15c4 (Qwen cost), A06-H29 (13 questions), ADD-07 (precision split), ADD-08 (checkpoint pairing), ADD-13 (role overlap), ADD-14 (cost records).
- `BLOCKED`: 159 fine-tune cells, Haiku's cost (A06-T4-r15c1), paper tables (A01-paper-tables).
- `NOT_RUN`: A08-second-host, the VPS replay.

## Provenance (A01)

- The baseline equals upstream `main` at intake, and is 30 commits after the commit tagged `v2` (`47c4f8a7`, tag object `471a4508`).
- Items, answer key, blind files, issued-ID file, re-keyed items and judge records are byte-identical at `v2` and at the baseline.
- 1,698 input files match their registered digests; all JSON files pass the strict reader.

## Formal content (A02 to A05)

| Measure | Value |
|---|---|
| Gold formulas read, declared propositions only | 294 of 294 |
| Satisfiable / valid | 294 / 0 |
| Golds with an unused proposition | 12, in 3 items |
| Gold pairs | 416: 248 nested, 168 incomparable, 0 equivalent, 0 disjoint |
| Item shapes | 53 chain, 11 bounded, 2 strongest-only, 8 weakest-only, 15 branching, 8 cross-cutting |
| Items with a strictly weaker pair | 89 of 97 |
| Items with an active word satisfying every reading | 97 of 97 |
| Visible trace = machine word | 390 of 390 |
| Gold/trace acceptance: independent = stored = Spot | 1,358 of 1,358 |
| Labels: derived = item = key | 390 of 390 |

## Scores (A06)

| Source | Cells | Match | Differ | Blocked |
|---|---:|---:|---:|---:|
| `results.md` one-run table | 60 | 60 | 0 | 0 |
| `results.md` by ambiguity type | 32 | 32 | 0 | 0 |
| `results.md` three-run table | 24 | 24 | 0 | 0 |
| `results.md` ten-run table | 59 | 57 | 1 | 1 |
| `results.md` old/new ten-run means | 16 | 16 | 0 | 0 |
| `results.md` 58-item key | 30 | 30 | 0 | 0 |
| README, prose and abstract claims | 34 | 33 | 1 | 0 |
| **Total** | **255** | **252** | **2** | **1** |

- All 147 prediction files equal an independent re-extraction from the raw replies.
- The upstream scorer agrees with the independent scorer on all 49 runs; all six `consistency.json` files replay byte for byte.
- 27,811 formula answers (660 invalid) gave 55,494 distinct comparisons, all decided. 41,854 are inequivalent, each with a confirmed separating word, 855 of
  them separated only by a solver word. 13,640 are equivalent by Spot.
- The upstream and independent parsers give the same tree, or both reject, on 11,267 distinct formulas.
- Upstream `build`, replayed in scratch, recreates all six benchmark files byte for byte.

## Adversarial controls (A07 and ADD)

| Mutation or probe | Result |
|---|---|
| Flip one acceptance bit | 1,358 of 1,358 rejected |
| Replace one label (item side, key side) | 780 of 780, 780 of 780 rejected |
| Alter visible trace only / machine word only | 390 of 390, 390 of 390 rejected |
| Malformed formulas, undeclared atoms, malformed words | 26, 7 and 15 kinds, all rejected |
| Random formula/word pairs, independent against Spot | 3,000 of 3,000 agree |
| Always `depends` | 0.0 / 0.0 / 100.0, balanced 33.3, overall 50.3 |
| One gold reading for every trace | 100.0 / 100.0 / 0.0, balanced 66.7 |
| Weakest reading everywhere | translate 97/97; enumerate exact 0/97, recall 39.4, precision 100.0 |
| All golds plus one extra | all-golds 97/97, exact 0/97 |
| All golds, one repeated | exact 97/97 |
| Meaning changed on item, re-keyed and blind sides together | passes equality gates as registered; input digests catch it |

All `-U` controls behaved as predicted from the source: see FINDINGS O4 to O6.

## Supplementary

- Human check of created items: 60 rated, 8 blank, 48 agree, kappa 0.56; 12 human-yes/judge-drop, each with one vote. Reproduced.
- Judge records: 736 voted readings; `kept` equals "at least 2 of 3" throughout; golds equal kept readings for all 97 items.
- Batch prompts: 31 files carry exactly the 878 blind questions.
