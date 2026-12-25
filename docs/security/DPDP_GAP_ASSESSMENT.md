# DPDP Act and healthcare privacy: gap assessment (Phase 24)

**Written by the developer on 2026-12-23. This is not legal advice and PreventVital does not claim compliance.** Every line needs a
data-protection lawyer **[LEGAL]**. It continues `PRIVACY_IMPACT_ASSESSMENT.md`.

> **2026-12-25: the act and the rules have now been read in the original.** Result, breach times, one-year question and a correction (90 days is the limit for answering complaints):
> [Phase 16 privacy papers](../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md).

## Dates

The government notified the Digital Personal Data Protection Rules, 2025 on 14 November 2025 (some law firms give the gazette
date as 13 November). Rules 3, 5 to 16, 22 and 23, which hold most duties (notice, security safeguards, breach notification), start
18 months later, in **May 2027**. Sources: [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2190655),
[Mondaq](https://www.mondaq.com/india/privacy-protection/1708314/update-indias-digital-personal-data-protection-framework-comes-into-effect),
[Chambers](https://chambers.com/articles/s-r-data-india-s-digital-personal-data-protection-regime-takes-effect).
The rule text itself could not be opened from the development environment. Exact figures (for example how long logs must be kept
or how quickly a breach must be reported in detail) were **not verified** and must be read from the gazette.

## Gaps

| Topic | In the software today | Gap |
|---|---|---|
| Notice | Versioned notice per purpose | Draft wording; not translated; not reviewed |
| Consent | Separate, never preselected, easy to withdraw; withdrawal stops use and removes derived records | Consent managers not supported |
| Children | Personalised output excludes minors | **No age check and no verifiable parental consent** |
| Access and correction | View, correct, PDF of a report | Full export exists in the API since 2026-12-25; no page; legal check open |
| Erasure | Grace period, then erasure; survives a restore since Phase 24 | Retention periods are developer proposals |
| Grievances and nomination | None | **Contact, process and nomination are missing** |
| Security safeguards | Encryption, access control, logs, backups, monitoring counts | No independent test; database host encryption and log storage depend on the operator |
| Breach notification | Incident procedure and alert signals | No named person, no template for the Board or the people affected |
| Processors and location | No processor used; no data leaves the server | Hosting contract and location are undecided |
| Significant data fiduciary duties | — | Whether they apply is undecided |
| Health sector rules | No ABDM or clinician sharing | ABDM Health Data Management Policy, clinical record retention and telemedicine rules not assessed by a lawyer |

## Needed before real users

1. Legal review of notices, legal basis, retention and the children's question.
2. A grievance contact and a named person for breaches.
3. Hosting contract and location.
4. Independent security assessment.
