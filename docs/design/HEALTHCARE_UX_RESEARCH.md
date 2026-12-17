# Healthcare UX research (Phase 12)

Purpose: record which published findings shaped the Phase 12 report and dashboard design, how each source was
checked, and what was deliberately **not** adopted. This is a design rationale, not a clinical evidence review.
New medical evidence acquisition and clinical review remain Phase 18 responsibilities.

## How sources were checked (2026-12-17)

| Source (as supplied) | How it was read | Relevant? |
|---|---|---|
| JMIR 2024;26:e53993 (van der Mee et al.) | jmir.org is not reachable from the build environment; the abstract was read from PubMed (PMID 39133906, PMCID PMC11347896) | Yes: systematic review of lab-result presentation formats |
| JMIR 2020;22(12):e18725 (Zhang et al.) | Abstract from PubMed (PMID 33284117, PMCID PMC7752528) | Yes: patient challenges and needs when reading lab results |
| PubMed 30407910 (Witteman and Zikmund-Fisher, Clin Chem Lab Med 2019) | Abstract from PubMed | Yes: 10 recommendations for communicating lab results |
| odphp.health.gov/healthliteracyonline | Not reachable from the build environment (host blocked) | Not read; principles below are NOT attributed to it |
| ahrq.gov health-literacy patient education | Not reachable from the build environment (host blocked) | Not read; principles below are NOT attributed to it |

Only abstracts were read. Full texts were not reviewed, so no finding below depends on detail that is only in a full
text. A reviewer should read the full texts and the two health-literacy guides before Phase 18 and update this file.
[SPEC] Request: allow `odphp.health.gov`, `www.ahrq.gov` and `www.jmir.org` for the documentation review.

## Findings and how they were applied

| Finding (source) | Applied in PreventVital | Not adopted, and why |
|---|---|---|
| Horizontal bars with coloured blocks gave the highest satisfaction and usability; adding the reference range increased perception (van der Mee 2024) | `BiomarkerRangeIndicator`: a horizontal bar drawn from the **printed** range, the value marker, and the value and range always shown as text | "Personalised goal ranges": no approved methodology for individual targets exists (§15). Not implemented |
| Most studies used mock results; action and memory were rarely measured (van der Mee 2024) | Design claims are kept modest; a usability protocol with real participants is defined (`PATIENT_USABILITY_PROTOCOL.md`) | No claim that the design improves understanding or outcomes |
| Patients need generic information (reference range) and contextual information (what to do or ask next) (Zhang 2020) | Three explanation levels per biomarker: what the test measures, what my recorded result means, what to discuss with my doctor | "AI-based personalised recommendations": generative answers stay research-only (Phase 11); no recommendations are produced |
| Normality of results, health literacy and technology proficiency change how people perceive portals (Zhang 2020) | Simple view is the default; large-text mode; plain-language status words ("Above the printed range") with an icon, never colour alone | — |
| Provide a clear takeaway for each result (Witteman 2019, rec. 1) | Each card leads with one sentence: the value, the printed range and the arithmetic comparison | The takeaway never states health, disease or severity |
| Signal whether differences are meaningful (rec. 2) | Numerical changes are shown as numbers only, with "This change has not been judged" | No "improved/worse" labels: no approved method for meaningful change (§15) |
| Provide thresholds for concern and action (rec. 3) | Only the laboratory's own critical flag and approved clinical notices trigger red/urgent styling | No thresholds are invented; distance outside a range never sets severity (§20) |
| Allow custom reference ranges (rec. 4) | — | Not adopted: would require clinical governance; out of scope for Phase 12 |
| Ensure accessibility; design for new and experienced users (rec. 5, 8) | WCAG 2.2 AA target; Simple and Detailed views hold the same information (§16) | — |
| Design with users; collaborate with experts (rec. 7, 10) | Usability protocol written; clinical review is routed to the Phase 18 process | No usability sessions have been run. No clinician has reviewed the designs |

## Principles used throughout

1. The printed laboratory range is the only comparison frame, and it is named as such ("printed range").
2. Inside the range is "not proof of good health"; outside it is "not a diagnosis".
3. Missing is shown as missing (grey, "Not recorded", "Comparison unavailable" with a reason). Never assumed normal,
   never assumed poor.
4. Every number has its unit, date and source next to it.
5. Emergency information comes first and is never hidden behind a view mode.
