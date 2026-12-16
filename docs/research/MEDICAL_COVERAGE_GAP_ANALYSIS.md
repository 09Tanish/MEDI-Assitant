# Medical coverage gap analysis (PR 8B)

Status: generated evidence of coverage, **not clinical review**. Every number below comes from
`tools/build_gap_backlog.py`, which reads the committed corpus and `preventvital/knowledge/profiles.py`. Re-run
`python tools/build_gap_backlog.py --check` to confirm the committed files are current.

## Method

* The coverage grid is conditions x 31 knowledge dimensions (definition, causes, symptoms, emergency warning
  signs, India-specific evidence, ...). A cell is **complete** when at least one approved-licence corpus section
  mapped to that condition and dimension has at least 300 characters, **partial** when matching sections exist but
  all are shorter, and **missing** otherwise. The grid measures whether text exists. It does not say the text is
  correct, current or sufficient [CLINICAL].
* `knowledge/backlog/coverage_snapshot_before.json` was taken on the PR 8 corpus before any PR 8B acquisition.
  `coverage_snapshot_after.json` was taken after it. Both are committed so the comparison can be reproduced.
* PR 8B added 17 conditions (88 in total). To keep before/after comparable, the snapshot also reports totals for
  the **original 71 conditions** only (`original_totals`).

## Before and after (measured)

| Grid | Complete | Partial | Missing | Cells |
|---|---:|---:|---:|---:|
| Before PR 8B (71 conditions) | 509 | 56 | 2,275 | 2,840 |
| After PR 8B, same 71 conditions | 880 | 84 | 1,876 | 2,840 |
| After PR 8B, all 88 conditions | 1,008 | 100 | 2,412 | 3,520 |

On the original 71 conditions, complete cells rose from 509 to 880 (+371) and missing cells fell from 2,275 to
1,876. Partial cells rose from 56 to 84 because new sources touched cells that had none before. Most cells are
still missing: 66% of the original grid and 69% of the 88-condition grid.

## The partial cells were re-verified

The task asked for the 56 partial cells to be verified. All partial cells (100 in the 88-condition grid, which
includes the original ones) were recomputed from the corpus. The source ids, section titles and character counts
are in `partial_cell_verification` in `knowledge/backlog/gap_backlog.json`. Each one is partial because every
matching section is under 300 characters. For example, `coronary_artery_disease:weight` is backed only by a
242-character CDC section and a 105-character one. All 100 are flagged `needs_human_check: true`: whether a short
section is enough is a clinical judgement that has not been made.

## Prioritised backlog

`knowledge/backlog/gap_backlog.json` lists every open (missing or partial) cell: 2,512 items. Each item has:

* `specialty`, `importance`, `prevention_relevance`, `emergency_relevance` and `india_relevance` flags;
* an `evidence_route`: the kind of source that could fill the cell, e.g. patient education, an open-access review,
  or Indian peer-reviewed/government material;
* `licensing_need`, `review_need`, `priority_score` and `rank`.

The flags and weights are an engineering prioritisation, not a clinical one [CLINICAL].

Summary: 446 high-importance items, 396 emergency-relevant and 399 India-relevant. By specialty: oncology 603,
general medicine 570, cardiology 520, endocrinology 334, neurology 233, pulmonology 121, nutrition 81,
nephrology 38, emergency medicine 12.

The highest-ranked gaps are of two kinds:
* **Emergency warning signs** for conditions whose sources do not list them: anaemia, breast and cervical cancer,
  CKD, dyslipidaemia.
* **India-specific evidence** for cardiac conditions: arrhythmias, AF, aortic disease, MI, myocarditis, and also
  hypoglycaemia.

Dimensions that are still mostly empty across all conditions include prognosis (2 of 88 complete),
summary key points (6), physical activity (9), weight (7) and sleep/stress (8).

## Requested but not acquired

These are recorded in `profiles.REQUESTED_NOT_ACQUIRED` and in the backlog:

| Item | Why |
|---|---|
| Rheumatic heart disease education | NHLBI has no RHD topic and MedlinePlus covers it only within heart valve disease. One Indian CC BY quality-of-life study was acquired; definition, prevention and treatment remain missing. |
| Lp(a) in South Asians | No CC BY source was found by the PubMed Central search. |
| ApoB test | No MedlinePlus or other public-domain test page exists. |
| Cystatin C test | No MedlinePlus test page exists. |
| ICMR / MoHFW / RSSDI guideline text | Hosts unreachable from the build environment, or licence not verified. See `SOURCE_ACCESS_AND_LICENSING.md`. |

## What this analysis cannot tell you

* Coverage is not correctness. A complete cell can still be outdated, US-centred or wrong for an Indian patient.
* Mapping sections to dimensions uses heading and keyword rules written by the developer. Some sections are
  mapped to the wrong dimension, and some relevant sections are missed.
* Emergency and India relevance flags are developer judgements and need clinical review.
