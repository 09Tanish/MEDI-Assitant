# Completion of the remaining engineering: evidence and what is left

2026-12-29, branch `feature/completion-integration`, stacked on [#50](https://github.com/09Tanish/MEDI-Assitant/pull/50). **Research prototype. Not merged, not deployed, not clinically approved.** Every check here was made by the
developer (an AI system) with invented data. None of it is an independent test. Progress and commits: [execution state](../product/EXECUTION_STATE.md). Start on Windows: [guide](../WINDOWS_D_DRIVE.md).

## 1. Evidence, by application

The two products are listed apart. No figure below is a sum over both.

| Application | Work | What is there now | Evidence | Not shown by it |
|---|---|---|---|---|
| Both | SEP-5, SEP-6 | Each has own release file, stop, images and version; the release of one does not release the other | `tests/assurance/test_governance_per_application.py`, `test_two_releases.py` | Behaviour on a real host |
| Both | Deletions | A deletion and its cancellation survive a restore | `tests/integration/test_my_data_after_restore.py` | A restore of real data |
| Both | Images | No local data in an image; base image fixed by checksum | `test_two_releases.py`, both images started in production mode | Signed images |
| MediBot | MB-01 | Help without recognition, next to every answer | `tools/browser/medibot_check.js` | Crisis recognition (RB-1) |
| PreventVital | F11 | VITA never uses MediBot's 78 entries | `test_content_release_policy.py` | – |
| PreventVital | AI-01 | More everyday wordings find an answer: 262 to 271 of 300 own probes | [record](../evaluation/VITA_ANSWERS_AI01.md) | Correctness; the 38 of 100 of the final evaluation was not measured again |
| PreventVital | AI-02, UX-03 | Unsure values come first; the server refuses to confirm an unsure value nobody looked at | REQ-227 | Accuracy on real reports |
| PreventVital | AI-03 | Import continues after a stop; every start loads the search | REQ-230, [how](../operations/KNOWLEDGE_IMPORT.md) | PO-06 stays recorded until somebody else has measured it |
| PreventVital | OPT-01 | Fewer and shorter requests | [record](../operations/PERFORMANCE_OPT01.md) | Speed on a real host |
| PreventVital | UX-01 to UX-04, UX-10 | Design, Home, My Data, reports, trends, clinical workspace | REQ-226 to 229, browser checks | Whether people understand it |
| PreventVital | UX-05, UX-07, UX-08 | Body explorer by mouse, touch and keys; Heart Health; care plan and study participation | REQ-232 to 234; browser checks 271, 159, 59 | Whether a number stands on the right organ: 26 of 62 were moved in review, no anatomist has looked |
| PreventVital | UX-06 | Six states of an answer, each said in words | REQ-235; browser check 133 | Correctness of the answers |
| PreventVital | UX-09 | Pages at 360 px, larger areas to touch, 112 and 14416 without connection | REQ-236; browser check 71 | A real phone |
| PreventVital | UX-11 | No fixed text left in the code of the pages; medical text stays English until approved | REQ-237, `fixedText.test.ts` | Any new translation |

## 2. Final checks of the joined state

| Check | Application | Result |
|---|---|---|
| Server tests, SQLite and PostgreSQL | both, by folder | 3,451 passed, 4 skipped. In the full run 2 of them failed, because the change record was not written yet; they passed after it |
| Page tests | PreventVital | 226 passed |
| 597 stored messages, safety decision compared with the state before | both | 0 different, with and without released content |
| Every page, 3 accounts, desktop and phone, axe WCAG 2.2 AA | PreventVital | 434 of 434 |
| Help numbers in view | PreventVital | 316 of 316 |
| MediBot started alone | MediBot | 57 of 57 |
| Journeys: patient, account, corrections | PreventVital; corrections also MediBot | 65, 20, 317, all passed |
| Type check, circular packages, API description | both | no error, 0, 247 operations without a problem |

The final check found four faults, all corrected: numbers beside the organ, tick boxes of 20 px, a blank page without 112 when the connection is lost, and a data copy without its key in the Windows guide.


## 3. What only people outside can do

Nothing in this list can be replaced by more programming.

| Needed | Who | Blocks |
|---|---|---|
| Independent crisis and emergency test (**RB-1**, 85 of 91 recognised) | Clinical safety officer, psychiatrist, outside writers | Every use by patients, both applications |
| Independent check of the release locks (**RB-2, RB-3**) | Second engineer, assessor | Production |
| Two clinicians for each text; none is approved | Clinicians | All medical content in production |
| Hazard severity, 83 hazards and seven candidates | Safety officer | Safety case |
| Opinion on the medical device, privacy opinion, licence decision | Regulatory professional, lawyer, owner | Any distribution or patient use |
| Real laboratory reports, handled lawfully | Laboratory, privacy professional | Any claim about reading accuracy |
| Outside questions and two graders for VITA | Graders | Any claim about answers |
| People reading invented reports; screen reader users; real phones | Ethics committee first, then testers | Any claim about understanding or access |
| Translators for Hindi and Telugu with medical review | Translators, clinicians | Medical text in these languages |
| Anatomist for each drawing, cardiologist for the heart texts | Specialists | Approval of body and heart pages |
| Penetration test | Security firm | Production |
| Host, operator, people who receive alerts, key service, signed images | Owner | Deployment |
| Review and merge of the stacked pull requests, protection of `main` | Owner, second engineer | SEP-7 (folders), one version for all |

Two functions for a pilot stay open on purpose: a full incident form for studies (SG-9), and a signal to a doctor on duty (SG-11). A privacy professional and an ethics committee must first say whether they are wanted.

## 4. Left out on purpose (optional)

The turning 3D body (step 2 of UX-05; needs reviewed models), moving the folders (SEP-7), the repetition of the product comparison with the products in hand (RES-01; needs accounts and devices), and native apps.
The comparison itself is section 2 of the [plan](../product/PREVENTVITAL_2_MASTER_PLAN.md).
