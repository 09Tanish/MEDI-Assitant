# A06: Security and privacy

Baseline `f43e736`, 2026-12-23. Written by the agent that also built the system. Details, root causes and acceptance criteria of each finding: [FINDINGS.md](FINDINGS.md).

The A06 specification was not received. The scope is derived from the master authorization. All tests ran against a local instance with
synthetic accounts. This is not a penetration test.

## Verdict

Patient records are well separated and well protected. The weak area is the front door: password reset, sign-in limits and staff
sign-in all need work before anybody real gets an account.

## Experiment: does the sign-in limit hold?

| Step | Result |
|---|---|
| Wrong passwords until the block | 10 |
| Cheap anonymous requests until the block disappeared | 1,050, in a few seconds |
| Further wrong passwords then possible | 10 |

## Findings

| ID | Priority | Finding | Effort |
|---|---|---|---|
| 06-002 | P1 (blocks release) | A person who forgets the password cannot get back in: the reset link leads to a page that does not exist | S |
| 06-003 | P1 (blocks release) | Anyone can clear the sign-in limit by sending about 1,000 cheap requests | S |
| 06-004 | P1 (blocks release) | Administrators and clinicians sign in with a password only | M |
| 06-008 | P1 (blocks release) | No independent penetration test and no legal privacy review | XL |
| 06-005 | P2 | If the environment setting is missing, the application starts in development mode | S |
| 06-006 | P2 | Registration shows whether an e-mail address has an account, and addresses are not verified | M |
| 06-007 | P2 | Nine known advisories in ChromaDB, orjson and Pillow have no fixed release | M |
| 06-010 | P2 | Keys, audit log and backups depend on the same operator and place | M |
| 06-009 | P3 | The one-year chat cookie is marked Secure only on Render | S |
| 06-001 | S | Access control, consent, erasure and encryption hold in tests and on the release image | – |

## Privacy

Consent, withdrawal, export and deletion work in the release journey. Whether they meet the DPDP Act is a legal question. The Rules
were notified in November 2025, and [most duties are reported to start after 18 months](https://www.legal500.com/firms/237811-saga-legal/c-india/news-and-developments/the-privacy-timer-starts-now-analysing-the-dpdp-rules-and-its-18-month-countdown),
in May 2027. The legal text itself was not checked.

## Existing records that stay open

W08. Threat model entries S1, S4 and S5 need the additions in 06-002 and 06-003.
