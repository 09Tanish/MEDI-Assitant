# A03: Laboratory reports and data quality

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A03 specification was not received. The scope is derived from the master authorization.

## Verdict

What the reader extracts is right. What it misses, it does not mention. That second point matters more to a patient.

## Experiment: 25 new synthetic reports, frozen before the only run

| Page design | Results | Read | Right value | Wrong test | Reports refused |
|---|---|---|---|---|---|
| Sections, PDF | 27 | 27 | 27 | 0 | 0 of 5 |
| Reference range before result, PDF | 27 | 27 | 27 | 0 | 0 of 5 |
| Sections, scanned | 27 | 27 | 27 (2 unit errors) | 0 | 0 of 5 |
| Dotted lines, PDF | 27 | **6** | 6 | 0 | 2 of 5 |
| Photo with strong shadow | 27 | **0** | – | 0 | 5 of 5 |

"Wrong test" counts values given to another test. Seven values had no test although the catalogue has it (03-003). The set comes from
the developer agent and says nothing about how common each design is. The photo test checks the reader only; production refuses photos.

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 03-001 | P1 (blocks release) | Results can be missing from a read report without any warning | M |
| 03-005 | P1 (blocks release) | No real laboratory report has ever been tested | XL |
| 03-003 | P2 | Common printed names are not recognised: "Glycosylated Haemoglobin (HbA1c)" and "25-OH Vitamin D (Total)" | M |
| 03-004 | P2 | A readable photo with a strong shadow is refused completely | M |
| 03-002 | S | What is read is read correctly: no wrong value and no wrong test on unseen layouts | – |

## Existing records that stay open

W13, W14, W16, W17, W21, W23, W26 and W27. W27 (ranges split by age or sex) is also a safety gap and belongs in the same work
package as 03-001.
