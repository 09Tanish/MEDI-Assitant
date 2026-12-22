# Protocol: external validation of cardiovascular risk models in Indian adults (CR-15)

**Status: draft protocol. No participants, data, outcomes or results exist.** It needs an independent principal
investigator, a statistician, ethics approval and a data agreement before it can start. Synthetic data cannot answer it.
Reporting follows TRIPOD+AI (PMID 38626948); risk of bias uses PROBAST+AI (PMID 40127903).

| Item | Plan |
|---|---|
| Objective | Measure how accurate existing models are in Indian adults. No model is developed. |
| Models | Primary: Globorisk office and laboratory, India parameters. Secondary: WHO South Asia charts, PREVENT and PCE, if they can be implemented exactly. Equations are locked by hash before outcome data are opened. |
| Design | Prospective cohort, or an existing cohort with baseline measurements and followed-up outcomes |
| Population | Adults aged 40 to 80 in India without known cardiovascular disease; urban and rural sites in several regions |
| Exclusions | Known heart attack, stroke or angina; pregnancy; missing consent |
| Predictors | Exactly as each model defines them. Blood pressure by protocol (repeated readings, validated device). |
| Outcome | First fatal or non-fatal heart attack or stroke, judged by a panel that cannot see predicted risk |
| Horizon | 10 years. Five-year results are reported as such and never presented as 10-year validation. |
| Sample size | Riley method for external validation (PMID 34031906): chosen so that observed/expected, calibration slope, C statistic and net benefit are precise enough. The statistician sets the target widths. See the example below. |
| Calibration (primary) | Observed/expected ratio, slope and a flexible calibration curve, overall and by subgroup |
| Discrimination | Harrell's C with 95% confidence interval |
| Clinical usefulness | Decision curves, at thresholds the clinical committee sets in advance |
| Subgroups | Sex, age band, urban/rural, region, diabetes, smokeless tobacco, socio-economic group |
| Missing data | Report the amount and pattern; multiple imputation for the *study analysis* only. The product never imputes for a person. |
| Competing deaths | Non-cardiovascular death handled as a competing event |
| Bias checks | Loss to follow-up, outcome misclassification (verbal autopsy), treatment started during follow-up |
| If calibration is poor | Report it. A recalibrated model is a new model and needs new validation data. |
| Stopping rule for use | No release if calibration is unacceptable overall or in any main subgroup, using limits set before analysis |

**Worked example (arithmetic only, not a design decision).** For the observed/expected ratio, SE(ln O/E) = √((1 − φ) / (nφ)).
If 9% have an event (φ) and the 95% interval should be about ±20% (SE 0.10), then n ≈ 0.91 / (0.09 × 0.01) ≈ 1,010 people,
or about 91 events. Slope, C statistic and subgroups need more. The largest requirement decides.

## Three questions kept apart

1. **Is the arithmetic right?** Answered here by reference tests.
2. **Is the model accurate in India?** Answered only by this protocol.
3. **Does showing the result help people?** Needs a separate usability and impact study.

## Before anyone sees an estimate

Clinician approval of the exact model version, passed release gates, this validation or an accepted alternative, approved
wording, and an approved action for each result.
