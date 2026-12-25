# RLT-AMB-001A report

**Status: executed and sealed by the implementer; independent VPS acceptance pending.**

## Answer

The benchmark's formal content holds up. Every count, formula, reading relation, trace and trace label that could be checked was
reproduced without a model, by an evaluator that shares no code with the benchmark. The published scores follow from the committed
replies: 252 of the 254 published cells that could be recomputed match as printed. The differences lie in summary statements
and in the fine-tuning report, whose underlying predictions are absent from the repository.

These checks establish what the formulas mean and that the key is consistent. Whether each reading is a fair meaning of its
English sentence, and whether the list of readings is complete, stays a question for human review (001B).

## What each claim now rests on

| Claim | Result | Kind of evidence |
|---|---|---|
| 97 ambiguous items (58 old, 39 created), 294 clear controls, 878 questions (391, 97, 390) | Confirmed | Independent count and one-to-one matching |
| 390 traces: 97 yes, 97 no, 196 depends | Confirmed | Independent evaluation of all 1,358 gold/trace pairs; Spot agrees on all |
| Readings within an item are distinct (416 pairs) | Confirmed | Spot words, each confirmed by the independent evaluator |
| 248 nested pairs, 168 incomparable; 89 of 97 items have a strictly weaker pair | Confirmed | Non-implications: confirmed words. Implications: Spot alone |
| Clear controls carry the gold of their reading | Confirmed | Same formula, independently read |
| Astra and Fable scores (3 runs), four smaller models (10 runs), 58-item runs (3 models) | Reproduced | Independent scorer from raw replies; the upstream scorer agrees on all 49 runs |
| Fine-tuning scores (159 cells) | BLOCKED | Predictions are git-ignored upstream |
| Paper tables, cell by cell | BLOCKED | Full text could not be fetched; headline figures in the abstract agree |
| Readings are reasonable and complete | Outside 001A | Judge votes only: 127 golds have 3 of 3 votes, 167 have 2 of 3 |

## Discrepancies

1. **Fine-tuning headline pairs different checkpoints.** The README says all three families reach 88-90% `depends` and 89.7-91.6%
   balanced. For Inkling-2-Mini, the checkpoint with 89.7 balanced has 86.2 `depends`, and the one with 89.3 `depends` has 86.1 balanced.
2. **Fine-tuning precision disagrees between two tables.** Section 3 precision exceeds the weighted section 4 split by 1.0 to 2.6 points in
   all four rows, while recall agrees in all four.
3. **"Same wrong answer in all 6 runs" is 11 questions, not 13.** The figure 13 counts questions that each model gets consistently wrong; on two of them
   the two models give different wrong answers.
4. **Qwen's stated cost** is $10.27; the usage log sums to $10.05. Haiku's $2.93 has no cost record behind it.
5. **Roles overlap.** Astra and Fable created items and are evaluated. The exclusion of their own items is applied correctly in every score.

Evidence and further design observations are in [FINDINGS.md](FINDINGS.md).

## Two results that help in reading the scores

- Answering every trace from one gold reading, with no notion of ambiguity, scores **66.7%** balanced accuracy. That is a more informative floor
  than the published 33.3% for always answering `depends`. GPT-5.6 Luna (64.7), DeepSeek (69.0) and Haiku (73.9) sit near it.
- Always giving a weakest reading scores **97/97** on ambiguous translation. The authors say this themselves and added the other two tasks for that reason; both
  tasks do resist it (0/97 exact enumeration, 0% `depends`).

## Limits

- *Equivalent* and *implies* verdicts rest on Spot 2.16.3 alone. The independent evaluator found no counterexample, which is bounded
  evidence. *Not equivalent* verdicts are independently certified, all 41,854 of them in scoring.
- Score reproduction starts from committed replies. It neither regenerates model output nor reproduces training.
- No run record carries the prompt it answered, so the link from reply to exact prompt rests on file names and history.
- The v1 self-consistency study (9,150 samples) and the "inactive overlap" count of 80 in the relation analysis were not checked.
- The implementer (Claude) and the registration's author (ChatGPT) are AI systems. No model output decides any check, but authorship is not
  independent of AI.

## Implementation corrections before the sealed run

Development runs came before the sealed run, and they led to these changes. No registered expectation was edited.

- My scorer first accepted any gold of the item on clear rows. The published figures exposed it; clear rows now accept only their own reading, as
  documented, and a regression test covers it.
- One hand-derived value was wrong (`a U X b` on `a; a; ({}; b)` forever is true). Corrected by rederivation; Spot agrees.
- The N04 duplicate-gold check first demanded more than its registered criterion. It was aligned with the criterion, and the
  observation behind it became ADD-17, registered before it was measured.
- ADD-14 was first recorded as a passing diagnostic. Its registered wording is a claim, and the claim is false for Haiku, so it is `FAIL`.
- Spot's choice of example word depends on scheduling, so those words were moved out of the byte-compared results.
- The toolchain lock was committed one commit after the protocol because `.gitignore` excludes `env/`; both came before execution.
