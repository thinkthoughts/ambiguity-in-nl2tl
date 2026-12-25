# Paper correspondence record (intake, 2026-12-24)

- arXiv:2612.36541v1, submitted 22 Dec 2026, *Ambiguity Is Not Difficulty: Benchmarking Ambiguous Natural-Language-to-LTL
  Translation*, Lawrence Liu and Zhiyu Ni. Identity and headline figures were read from search-engine extracts of the
  abstract, HTML and PDF pages.
- Headline figures seen: 97 ambiguous requirements; 294 judge-voted readings, each with a Spot-verified clear rewrite; six models at
  85.8%-98.6% on clear rewrites; best exact enumeration 30.3%; four of six models recognise disagreement below 35%; fine-tuned
  families at 88.3%-89.3% `depends` and 89.7%-91.6% balanced; a separate v1 study of 9,150 sampled translations.
- An extract of the introduction says that creator, judge and evaluated models do not overlap.
- The full text was NOT read. The fetch service first refused the address, then rate-limited two attempts. Cell-by-cell
  comparison with the paper's tables is therefore BLOCKED (case A01-paper-tables). The repository's own `results.md` and
  `RESULTS.md` are the published source used for score reproduction.
- One shell HEAD request to the abstract page returned HTTP 200 during a connectivity survey; no paper content was taken that way.
- The repository baseline does not mention the paper or a tag for it. Upstream branch `docs/arxiv-link` (75c9346, unmerged at
  intake) adds the arXiv link and citation, which ties this repository to the paper.
- `results.md` states that the ten-run models used the `v2` tag's items, key and batches.
