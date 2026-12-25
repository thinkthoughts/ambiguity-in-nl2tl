# RLT-AMB-001A findings

Each entry gives the claim, the observation and the evidence. "D" entries contradict a published statement. "O" entries describe behaviour or scope;
several are design choices the authors document. Nothing here has been raised upstream.

## Discrepancies

### D1. The fine-tuning headline combines different checkpoints (ADD-08)

README: non-thinking SFT then F2 GRPO takes base models to "88-90%" `depends` "(89.7-91.6 on balanced)". `RESULTS.md` applies this to all three families, and an
extract of the paper gives 88.3-89.3 with 89.7-91.6. From `RESULTS.md` section 3:

| Inkling-2-Mini checkpoint | `depends` | balanced |
|---|---:|---:|
| GRPO v2 F2, step 10 | 86.2 | **89.7** |
| GRPO v2 F2, step 40 | **89.3** | 86.1 |

No single Inkling checkpoint reaches both ranges. Qwen4 (step 40: 89.3 and 91.6) and DeepSeek (step 20: 88.3 and 91.0) do. The checkpoint table does label step 10
"best `traces`" and step 40 "best `enum`", so the choice is visible there but absent from the headline.

### D2. Overall and split precision disagree (ADD-07; recall ADD-06)

The overall mean over 97 items should equal (58 x old + 39 x new) / 97.

| Row | Recall, section 3 / from split | Precision, section 3 / from split |
|---|---:|---:|
| Inkling v2 GRPO40 | 35.9 / 35.94 | 53.0 / 50.36 |
| Qwen4 v2 GRPO40 | 34.4 / 34.45 | 45.4 / 44.43 |
| DeepSeek v2 GRPO20 | 41.9 / 41.92 | 54.9 / 53.80 |
| DeepSeek v2 GRPO40 | 41.8 / 41.83 | 55.5 / 54.01 |

Matching recall suggests the same predictions with a different precision rule in one table. The predictions are not committed, so the cause is open. The README's
56.1% precision for new items comes from section 4.

### D3. "13 questions get the same wrong answer in all 6 runs of both models" (A06-H29)

Thirteen questions are answered consistently wrongly by Astra and also by Fable; the published item breakdown matches those 13. On `e0021`
(`same_later_011`) and `e0046` (`negation_scope_003`) the two models' wrong answers differ, so 11 questions fit the sentence as written.

### D4. Cost row (A06-T4-r15, ADD-14)

Qwen: $10.27 published; 322 logged records sum to $10.05 (their cost-detail fields sum to $10.24). Haiku: $2.93 published; 0 of 310 records carry a cost.
DeepSeek and Luna together: $2.85, reproduced.

### D5. Creators are also evaluated (ADD-13)

Astra (25 items) and Fable (32 items) created items and are two of the six evaluated models. `hard_benchmark/README.md` says so and applies exclusions, which this
replay confirms (72 and 65 items). An extract of the paper's introduction says creator, judge and evaluated models do not overlap. The full text was
unavailable, so its context is unread. Judges and evaluated models are disjoint as models; one judge and one evaluated model are both from DeepSeek.

## Observations on published presentation

### O1. README figures for the 39 new items are single-run values

They equal run 1 in all ten cells, while the paragraph above them reports three-run means. The three-run means differ:

| New items | Astra run 1 | Astra mean of 3 | Fable run 1 | Fable mean of 3 |
|---|---:|---:|---:|---:|
| translate, ambiguous | 73.7 | 71.9 | 65.0 | 70.0 |
| all golds found | 36.8 | 38.6 | 20.0 | 16.7 |
| exact set | 0.0 | 0.0 | 15.0 | 13.3 |
| `depends` | 93.9 | 89.8 | 56.1 | 54.4 |
| balanced | 94.5 | 95.4 | 85.4 | 84.8 |

### O2. A one-reading strategy scores 66.7% balanced accuracy (N07)

Correct evaluation of a single gold reading gives 100% on `yes` and `no` and 0% on `depends`. Low balanced scores near 66.7 therefore show commitment to one reading, which
supports the authors' interpretation. `depends` accuracy is the figure that carries ambiguity recognition.

### O3. Most `yes` traces are satisfied vacuously (ADD-12)

In 66 of 97 `yes` traces, every reading holds only because no implication's trigger ever fires. In 74 of 97, no proposition is ever true. Across all traces, 227 of 675 acceptances are of
this kind. The labels are correct. The `yes` class mainly tests recognition of an idle system.

## Observations on the scoring tools

### O4. Question identity leaves out proposition meanings (N03-U, N03-replay-binding)

`question()` builds its identity from task, item, sentence and trace, as its docstring says. If a proposition's meaning changed, `build` would keep the old ID. No reply, usage log or
batch record among 1,636 run files carries a copy or digest of its prompt. No such change was found: the 31 committed prompts match the blind files exactly.

### O5. The scorer is permissive about incomplete or malformed prediction sets (N06-U, N01-U)

Each of these exits 0 with no warning: an absent task file (task omitted), a conflicting duplicate ID (last wins), an unexpected ID (ignored), an unknown creator name such as
`Astra` with a capital (all 97 items scored). The committed runs are free of duplicate and unexpected IDs. Missing enumerate answers (14, 21 and 16) match the published
counts. Of Luna's 21, 6 were present as malformed JSON; of Qwen's 16, 13 were.

### O6. Repeated readings keep exact-set credit (N08)

The prompt asks for each meaning exactly once; scoring uses sets. Among 4,291 scored enumerate answers, 39 repeat a reading and 7 of those receive exact credit (Fable 1, Haiku 1,
Luna 1, Qwen 4).

### O7. "Same answer" for enumerate compares counts of extras (ADD-03)

Two runs count as the same when they hit the same golds and list equally many extra formulas. Comparing meanings lowers the counts slightly: Fable 31 to 30, Haiku 19 to 16, Luna 11 to
9, Qwen 3 to 2; Astra (44) and DeepSeek (6) stay.

### O8. Balanced accuracy averages rounded values (ADD-15)

Averaging exact fractions changes the last digit in 17 of 325 computed cells. Among published ones, Astra's run 1 is 93.3 by the documented rule and 93.4 exactly.

## Observations on the key

### O9. Three gold pairs are never separated by their item's traces (ADD-17)

`c32` readings 1 and 3, `c36` readings 1 and 2, and `c38` readings 1 and 5 receive identical answers on every supplied trace, although Spot separates them. The other 413 pairs are separated.
Each trace set is capped at six splitting traces.

### O10. Support for readings varies

167 of 294 golds were kept on 2 of 3 judge votes and 127 on 3 of 3. Another 159 readings had one vote and were dropped; the human check accepted 12 such readings among the
ten sheets reviewed. The authors note that the key may omit plausible readings. This is the main input for a 001B sample.
