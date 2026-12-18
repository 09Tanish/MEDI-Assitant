# SNOMED CT licensing (Phase 20, DQ-15, weakness W07)

**Decision: BLOCKED.** PreventVital does not use, ingest, distribute or activate SNOMED CT. W07 remains open
(status `in_progress`). Record: `governance/snomed_licence_record.json` (SNOMED-LIC-001). This is engineering research,
not legal advice [LEGAL].

## What was established (sources retrieved 2026-12-18; hashes in `governance/phase20_standards_research.json`)

| Item | Finding |
|---|---|
| Licensing basis | SNOMED International does not charge for use in Member countries; deployers there should register use with the country's National Release Centre (or MLDS where used). Non-Member territories need an annual affiliate licence and Statement of Usage via MLDS. |
| Web applications | SNOMED International states that "other modes of deployment e.g. web applications and browsers, will require special permission and fees applied". Applicability to PreventVital is an open question. |
| India | NRCeS publishes national releases and SNOMED CT refsets, consistent with India being a Member with NRCeS as NRC. **Not confirmed** from SNOMED International's member list (page returned 404). |
| Registration | Not started. Requires the repository owner as the registering party. |
| Permitted use | Unknown until the registration/licence terms are obtained. |
| Distribution | Open: whether SNOMED CT identifiers may appear in an open-source repository or public web app. |
| Attribution | Unknown until terms are obtained. |
| Version | No edition chosen; any future use records edition and release date. |
| UMLS | Not reviewed (nlm.nih.gov not reachable from the build); UMLS terms would not establish rights in India. |
| Permission evidence | **None.** |

## Open legal questions

See `open_legal_questions` in the record (Member status; NRCeS registration scope for a research web app;
web-application clause; identifiers in an open repository; attribution; users outside India).

## Safe fallback (in force)

Clinical concepts are carried as free text (`code.text`) and governed local identifiers. No SNOMED CT concept
identifiers, descriptions, refsets or maps exist in the repository or at runtime. Enforced by
`tests/dataquality/test_snomed_guard.py` (licence record blocked without evidence; runtime data scan; FHIR output
scan).

## Closing W07

Requires written registration confirmation or licence naming the permitted use, a named licensing reviewer and date,
and a recorded edition and version. Engineering cannot supply these.
