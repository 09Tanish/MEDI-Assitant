# Resources, outside dependencies and Phase 16 (CP-09)

> **Preparation only.** Nobody was recruited, no study was begun, nothing is approved. Every size, limit and deadline marked **proposed** comes from the
> developer. A clinician, a statistician, an ethics committee and a lawyer must check, change or reject it first.

## 1. Work of S3 and S5

Work of Phase 14 (S2, S4, content, hazards): about 3,700 hours, see its [report](../../quality/PHASE14_CLINICAL_VALIDATION_READINESS.md), section 5. **In addition:**

| Work | Assumption | Hours |
|---|---|---:|
| S3, clinicians | 200 cases, two people, 10 minutes, third person, start | 100 |
| Asking and choosing | 360 people asked, 20 minutes | 110 |
| Coordinators | 180 people, 4 hours each | 720 |
| Study doctor on duty | 34 weeks, every day, 1.5 hours of active work | 360 |
| Mental-health clinician | 34 weeks, 2 hours | 70 |
| Principal investigator | 34 weeks, 4 hours, and the protocol | 200 |
| Clinical safety officer | 34 weeks, 3 hours, and preparation | 140 |
| Judges of events and samples | Three people, 40 hours | 120 |
| Safety board | Four people, 8 meetings, 3 hours | 100 |
| Statistician | | 100 |
| Data manager | | 120 |
| Technical person | 34 weeks, 6 hours, and setting up | 285 |
| Legal, privacy, regulatory advice, ethics papers | | 120 |
| Outside security test | | 120 |
| Software gaps SG-1 to SG-11 with tests | To be authorized separately; developer's guess | 200 |
| Training | 12 people, 8 hours | 100 |
| **Sum** | | **about 2,965** |

Being reachable without working (nights are not covered; 34 weeks of study hours) is **not** in the sum and has to be paid too.

**Calendar (assumption):** step 1: 8 weeks; step 2: 9; step 3: 17, with 12 new people a week. Together 34 weeks. Before it: Phase 14 (9 to 15 months by its own assumption) and about 3 months for host,
rehearsals and approval. **S5 can hardly begin earlier than a year after the first signed contract.**

## 2. Costs

No offer was asked for, so **no total is given**. An invented sum in rupees would look more certain than it is.

| Item | Amount | Price for one | Source |
|---|---|---|---|
| Clinicians' hours (S3, doctor, mental health, investigator, officer, judges, half of the board) | About 1,040 h | [₹ … offer] | – |
| Coordinators | 830 h | [₹ …] | – |
| Statistician, data manager | 220 h | [₹ …] | – |
| Technical and software | 485 h | [₹ …] | – |
| Board members who are not clinicians; training | 150 h | [₹ …] | – |
| Advice, security test | 240 h, or fixed price | [₹ …] | – |
| Being reachable | 34 weeks, 3 persons | [₹ …] | – |
| Travel of participants | 180 people, 2 visits | [approved by the committee] | – |
| Insurance | 1 contract | [offer] | – |
| Fee of the committee; authorities | | [published fee] | – |
| Translation of the papers, printing, phone | | [offer] | – |
| Server, 2 GB | 10 months, 2 (pilot, test) | US$ 25 a month | [Render list](https://render.com/pricing), seen 2026-12-25; this host is an example, its place of data is **not** approved |
| Disk | 20 GB each | US$ 0.25 per GB and month | Same |
| Database, mail, key service, outside alarm | | [offer; sources differ] | – |
| Reserve | 20% (proposed) | | |

**Formula:** sum of (hours × rate) + being reachable + fixed prices + reserve. The server is a very small part (example: about US$ 600 for 10 months without the database); people are the cost.

**Smallest sensible decision:** do not budget S5 now. First the 410 hours of the [Phase 14 start](../../quality/PHASE14_CLINICAL_VALIDATION_READINESS.md). If the first look at crises fails again, nothing else of this page is needed.

## 3. Outside dependencies

**None is under contract.** Order: what blocks most comes first.

| # | Needed | For | Who can get it | Blocks | State |
|---:|---|---|---|---|---|
| D-01 | Clinical safety officer | Hazards, crisis limits, stop | Owner | Everything | Open |
| D-02 | Outside writers and judges of crisis messages; psychiatrist | P-11 | Officer | S5 | Open |
| D-03 | Reviewers of 10 or more fields | Content | Officer | S3 to S5 | Open |
| D-04 | Institution as sponsor or partner; principal investigator | All studies | Owner | S2 to S5 | Open |
| D-05 | Registered ethics committee | All studies | Investigator | S2 to S5 | Open |
| D-06 | Regulatory professional | Class, clinical investigation, deadlines | Owner | S5, Phase 16 | Open |
| D-07 | Data-protection professional | Consent, retention, host, breach | Owner | S2 to S5 | Open |
| D-08 | Insurance, treatment of injuries | S5 | Institution | S5 | Open |
| D-09 | 20 laboratories, data agreements | P-06 | Investigator | S2 | Open |
| D-10 | Biostatistician | Every plan | Investigator | S2 to S5 | Open |
| D-11 | Two sites with coordinators and rooms | S4, S5 | Institution | S4, S5 | Open |
| D-12 | Doctor and mental-health clinician on duty | Safety | Institution | S4, S5 | Open |
| D-13 | Host, key service, mail, outside alarm | S5 | Owner | S5 | Open |
| D-14 | Outside security tester | S5 | Owner | S5 | Open |
| D-15 | People who review the open pull requests | One accepted version | Owner | S2 to S5 | Open |
| D-16 | Translators and clinicians for Hindi and Telugu | R-3, papers | Officer | S4, S5 | Open |
| D-17 | Indian cohort with ten years | Risk figures only | Investigator | Nothing in the proposed scope | Open |
| D-18 | Licences of questionnaires, pictures, terminology | S4, S5 | Owner | Parts | Open |

## 4. Phase 16: what regulatory readiness needs first

Phase 16 is **not authorized**. Everything here is a question for the regulatory professional [LEGAL]; see the [classification draft](../../regulatory/REGULATORY_CLASSIFICATION.md).

| # | Needed | Today |
|---:|---|---|
| 1 | Written opinion for each function: medical device or not, which class, which rule | Draft of the developer; the CDSCO guidance of July 2026 was not read |
| 2 | One intended use, the same in software, papers and advertising | Draft |
| 3 | Closed report of Phase 14, and of the pilot with **all** events | None |
| 4 | Whether data of this pilot count at all without permission for a clinical investigation. The rules exclude data of studies done without permission from an application for a licence (page 34). **To be settled before S5** | Open |
| 5 | Quality management with a responsible person (ISO 13485 or what the rules ask for) | Change control only |
| 6 | Risk file with signed judgement of the remaining risk (ISO 14971) | 83 hazards, none judged |
| 7 | Software life cycle, safety class, usability file (IEC 62304, IEC 62366-1) | Parts; no assessment |
| 8 | Clinical evaluation by a qualified person | None |
| 9 | Manufacturer: legal entity, licence, label, instructions, contact | None |
| 10 | Plan for watching after release, deadlines for reports, recall | Drafts (P-10, safety plan) |
| 11 | Privacy, security and penetration test reports by outsiders | None |
| 12 | Rights to all contents, pictures, models; licence of the repository itself | The repository has no licence |

**Met: 0 of 12.** The standards are named from general knowledge and were not opened for this page.
