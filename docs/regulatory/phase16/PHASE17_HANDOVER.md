# Handover to Phase 17: deployment readiness

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

**Phase 17 is not authorized and not ready to begin.** This page says what it would need.

## Where things stand

| | |
|---|---|
| Frozen prototype | `research-demo-1.0.0`, `b7dc8fb`, unchanged |
| Code for a later version | 40 stacked pull requests; none reviewed by a person, none merged |
| Regulatory blockers | 15 open ([register](BLOCKER_REGISTER.md)) |
| Conditions of the pilot | 0 of 12 met ([matrix](../../clinical/phase15/ELIGIBILITY_MATRIX.md)) |
| Conditions for Phase 16 named in Phase 15 | 0 of 12 met ([list](../../clinical/phase15/RESOURCES_AND_DEPENDENCIES.md), section 4). This phase prepared the papers; it met none |

## Before a public server

| # | Condition | Who | Today |
|---:|---|---|---|
| 1 | All blockers with effect "any public use" closed in writing | Professionals, owner | No |
| 2 | Operator named, with contact, privacy person, safety officer | Owner | No |
| 3 | One version reviewed by people and accepted; `main` protected | Owner | No |
| 4 | First scope fixed: only functions with an opinion and passed gates | Safety officer | No |
| 5 | Host and contracts; data, logs and backups in India | Owner, lawyer | No |
| 6 | One-year question decided, notices and software agree | Lawyer | No |
| 7 | Restore without returning deleted reports (finding P-1) | Developer, after authorization | No |
| 8 | Outside security test on this host, results corrected | Security tester | No |
| 9 | Licence decision, list of parts | Lawyer, owner | No |
| 10 | Rehearsed: breach, emergency stop, restore, key change, rollback | Operator | No |
| 11 | People who read alarms and reports every day | Owner | No |
| 12 | Written decision to release, by the owner after the safety officer | Owner | No |

**Met: 0 of 12.**

## Software work that can be foreseen, not authorized

* ~~Deletions of single items and withdrawn consents also survive a restore (P-1).~~ Done on 2026-12-25; remainder in known limitation 172.
* Age check; contact and complaint path; nominee; purposes, recipients and staff actions in the export; page for export.
* Notices item by item, languages, link to the Board.
* Keeping of logs: one year, 180 days of it in India; keeping of data as the lawyer decides.
* List of all parts with every release. Decision on PyMuPDF.
* Gaps SG-9 and SG-11 of the pilot. Pages for reviews, invitations, emergency stop, withdrawal and export: [backlog](../../product/PREVENTVITAL_2_UI_UX_RESEARCH.md).

## Order proposed

First conditions 1, 2 and 4, because each can change what is built. Then 3, 6, 7, 9. Then 5, 8, 10, 11. Last 12. **Paying for a server before the opinions exist would not bring the release closer.**
