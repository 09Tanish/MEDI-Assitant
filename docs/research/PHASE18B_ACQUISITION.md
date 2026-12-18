# Phase 18B targeted acquisition and gap completion (§5)

Status: **21 sources acquired; none clinically reviewed.** The 60% (all conditions) and 80% (Tier 1) coverage
objectives are **not met**.

## Why 99 documents added only 5.6 points in Phase 18A

Coverage is measured per condition × topic dimension (definition, symptoms, risk factors, diagnosis, treatment,
prevention, emergency warning signs, when to see a provider, …). A cell counts as complete only when a document
*tagged for that condition* has a section whose *heading* matches the dimension and contains enough text. Phase 18A
added mostly research articles (structured as Background/Methods/Results) and pages for conditions already covered;
those rarely add new complete cells. The accessible US federal and WHO patient pages for the weak conditions were
already in the corpus. Low coverage is therefore largely structural: tagging and the heading-to-dimension rule, not
a simple shortage of documents. Raising it substantially needs either reviewed patient-education content written for
the missing dimensions or a reviewed change to the coverage method, not more scraping.

## Searches (NCBI E-utilities, PubMed Central, 2026-12-18)

All queries used the PMC filters `"open access"[filter] AND "cc by license"[filter] AND 2016:2026[pdat]`; the licence
was re-checked per article at acquisition. Selection was by title relevance; up to 8 hits per query were screened.

| Gap | Query (without the common filters) | Acquired |
|---|---|---|
| Rheumatic heart disease | `rheumatic heart disease[ti] AND India` | PMC9794947, PMC10171875 |
| Familial hypercholesterolaemia | `familial hypercholesterolemia[ti] AND (India OR "South Asia" OR review[pt])` | PMC9729145, PMC9344778 |
| Hypotension | `(orthostatic hypotension[ti] OR hypotension[ti]) AND review[pt]` | PMC13804416, PMC12327999 |
| Hypoglycaemia | `hypoglycemia[ti] AND (India OR Indian) AND diabetes` | PMC11361436 |
| Inherited arrhythmias | `(long QT syndrome[ti] OR Brugada[ti] OR inherited arrhythmia[ti]) AND review[pt]` | PMC11782167, PMC8401538, PMC4842929 |
| Conduction disorders | `(atrioventricular block[ti] OR heart block[ti] OR conduction disorders[ti]) AND review[pt]` | PMC7145901 |
| Myocarditis | `myocarditis[ti] AND review[pt] AND (diagnosis OR management)` | PMC13455772, PMC9144089 |
| Metabolic syndrome (India) | `metabolic syndrome[ti] AND (India OR Indian)` | PMC9109643, PMC10328303 |
| Pulmonary hypertension (India) | `pulmonary hypertension[ti] AND (India OR Indian)` | none suitable |
| Gestational diabetes (India) | `gestational diabetes[ti] AND (India OR Indian)` | PMC8467131, PMC9306388, PMC13018444 |
| Apolipoprotein B | PMC title search for apolipoprotein B with the same filters (91 hits screened by title) | PMC8635349 (AMORIS cohort) |

Manifest: `knowledge/manifests/phase18b_research_sources.json` (19 records, method `pmc_oa`, audience research,
each with topics, population, geography, study type and limitations). One candidate (PMC7824978) was dropped because
Phase 18A already holds it as `pubmed_33598387`.

## Apolipoprotein B

| Source checked | Result |
|---|---|
| MedlinePlus lab-test pages | no ApoB test page exists (404); Lp(a) page already in the corpus |
| heart.org (AHA) | HTTP 403 to automated access; not acquired |
| acc.org, lipid.org (NLA), my.clevelandclinic.org | not reachable from this environment (proxy); terms of reuse not verified |
| PubMed / PMC | AMORIS cohort (CC BY) acquired; Phase 18A already had an Asian-Indian apoB study and an Lp(a) source |

No assumption was made that these organisations publish suitable reusable ApoB material. A patient-level ApoB
explanation remains a gap.

## Two oversized Indian documents (bounded exception)

| Document | Size | Pages | Outcome |
|---|---|---|---|
| NHM RBSK *Diabetes in children* (2026) | 30.3 MB | 172 (pages 3–172 parsed) | acquired; `candidate` guideline version, excluded until approved |
| ICMR consensus on gastric cancer | 26.1 MB | 76 (pages 2–76 parsed) | acquired; `candidate` guideline version, excluded until approved |

The 16 MB global PDF limit was not removed or raised. A per-record exception (`pdf_max_bytes` ≤ 32 MiB, a page range
and a written reason) was added and recorded as CHG-2026-009 (see docs/security/MEDICAL_SOURCE_INTEGRITY.md). Both PDFs
are text-based, so no OCR was needed. One section of another record (pubmed_34577865, "8. The Indian Healthcare
System") was flagged by the instruction filter at ingestion and is never retrieved.

## Coverage before and after (Phase 18 coverage method)

| Measure | Phase 18A | Phase 18B |
|---|---|---|
| All conditions, unweighted | 34.2% | 35.3% |
| All conditions, weighted | 36.7% | 38.1% |
| Tier 1, unweighted | 44.9% | 47.8% |
| Eligible sources only (928), unweighted / weighted | – | 35.1% / 38.0% |
| Eligible sources only, Tier 1 | – | 47.7% |
| Objective | 60% all, 80% Tier 1 | **not met** |

Do not compare these with the historical 31% figure: the recalculated unweighted pre-Phase 18A baseline was 28.6%.

Corpus after Phase 18B: 972 register records, 931 acquired, 928 eligible. Indian sources: 9 of the 21 Phase 18B
additions are Indian, so Indian sources added across Phase 18 rose from 53 (18A) to 62; the whole corpus holds 105
acquired Indian sources (115 India/South Asia register records, including those not acquired).
