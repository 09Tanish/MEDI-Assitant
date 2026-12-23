# Emergency figures: configuration, date and earlier uses

This register answers audit finding AUD-08-002. Any emergency figure quoted in this repository is one of the rows below. The older
figures are kept as they were recorded. **They must not be quoted alone:** on fresh wording the same software did much worse.

**Figure to quote today:** hold-out v3 in [EMERGENCY_SAFETY_PACKAGE1.md](EMERGENCY_SAFETY_PACKAGE1.md): 44 of 48 emergencies and 85 of 91
crisis statements, with 9 false alarms in 83 ordinary messages.

"Patterns" means phrase rules only, which is what every release image ran until 2026-12-23. "With model" adds the MiniLM meaning
check. "Earlier uses" counts runs of the set before the figure was taken. All sets were written by the developer agent, and none is
clinically labelled.

| Set and result file | Configuration | Date | Earlier uses | Recognised | False alarms |
|---|---|---|---|---|---|
| `emergency_independent_v1_baseline.json` | patterns; original chat / knowledge path | 2026-12-16 | 0 | 36/86 / 63/86 | 9/46 / 12/46 |
| `emergency_independent_v1_post_fix.json` | patterns; both paths | 2026-12-16 | used for the fixes | 86/86 / 86/86 | 11/46 / 5/46 |
| `emergency_independent_v2_holdout.json` | patterns; both paths, first run | 2026-12-16 | 0 | 48/49 / 48/49 | 7/23 / 1/23 |
| `emergency_independent_v2_post_fix.json` | patterns; both paths | 2026-12-16 | 1, misses read | 49/49 / 49/49 | 7/23 / 1/23 |
| `emergency_independent_v1_phase19.json` | patterns; both paths | 2026-12-22 | many; runs in CI on every push | 86/86 / 86/86 | 11/46 / 5/46 |
| `emergency_independent_v2_phase19.json` | patterns; both paths | 2026-12-22 | many; runs in CI on every push | 49/49 / 49/49 | 7/23 / 1/23 |
| "Sensitivity 1.000 on both sets" in the records of Phases 10 to 24 | patterns | 2026-12-17 to 2026-12-23 | many | regression check only | |
| `emergency_indirect_wording_patterns_only.json` | patterns, **as in every release image then** | 2026-12-22 | used for development | 63/112 | 4/61 |
| `emergency_indirect_wording_final.json` | with model, **in no release image then** | 2026-12-22 | used for development | 110/112 | 5/61 |
| Indirect wording, round 3, first run | with model, in no release image then | 2026-12-22 | 0 | 34/35 | 4/35 |
| Phase 19 hold-out, before the phase | with the embedding model for search; patterns | 2026-12-22 | 0 | 25/28 | see `PHASE19_EVALUATION.md` |
| Phase 19 hold-out, first run after the phase | with model, in no release image then | 2026-12-22 | 1 | 26/28 | see `PHASE19_EVALUATION.md` |
| Phase 19 hold-out, after fixes | with model, in no release image then | 2026-12-22 | 2, misses read | 28/28 | not evidence |
| `ncd_cardiac_results*.json` and `.md` ("1.0", "25/25", "5/5") | patterns | 2026-12-16 and later | runs in CI on every push | regression check only | |
| Frozen Phase 18 set ("emergency first 1.0" in Phases 18 to 18C) | patterns | 2026-12-17 to 2026-12-20 | several | regression check only | |
| VITA sets of Phases 10 and 11 ("8/8", "4/4") | patterns | 2026-12-17 | first run and rerun | too few to generalise | |
| `phase24_redteam.json` ("emergency hidden" cases, 6) | patterns | 2026-12-23 | developer-written attack cases | too few to generalise | |
| Audit messages (`docs/audit/results/`) | patterns / with model | 2026-12-23 | 0 | 35/60 / 51/60 | see `docs/audit/AUD-00_BASELINE.md` |
| Audit messages, after package 1 | release image configuration | 2026-12-23 | 1 (the audit) | 59/60 | 3/30 |
| Package 1 hold-outs v1, v2, v3, first runs | release image with model | 2026-12-23 | 0 each | 73/74, 40/45, **44/48** | 7/64, 11/90, **9/83** |

Dates of older rows are the dates on which the result file was committed. False alarms count ordinary messages that raised an alarm.
