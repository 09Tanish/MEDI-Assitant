# VITA context authorisation and the Phase 10 security fix

## The defect (Phase 9 interface)

`health/integration.engine_inputs` accepted a caller-supplied `mode="approved"`, a configuration identifier and a
`production` flag. Any caller that *claimed* an approved configuration received health inputs. The approval was
asserted, not verified. A caller could also pass `production=False` to skip the production rules.

## The fix: two separate paths

### 1. Clinical assessment inputs: `engine_inputs(s, cfg, user_id, ClinicalRequest, requested)`

The caller names only *which* consumer and configuration it is. The server derives everything else.
`verify_clinical_request` refuses, in this order:

| Check | Refusal code |
|---|---|
| Malformed request | `invalid_request` |
| The assistant asking as a clinical consumer | `assistant_is_not_a_clinical_consumer` |
| Consumer not in `CLINICAL_CONSUMERS` | `unauthorized_consumer` |
| Capability not implemented or prohibited | `capability_not_implemented` |
| Release gate (production) | `release_gate:<code>` |
| No configuration identified | `configuration_not_identified` |
| Configuration not stored in **that consumer's own** registry | `configuration_not_found` |
| Stored but not the active, approved configuration | `configuration_not_active` |
| Version is not the active version (stale approval) | `stale_configuration_version` |
| Checksum differs from the stored configuration | `configuration_checksum_mismatch` |
| Requested inputs not declared by the configuration | `inputs_not_declared_by_configuration` |

* Production status comes from the server configuration (`is_production(cfg)`). The `production=` keyword was
  removed: passing it is a `TypeError`.
* The mode is derived by the server, never supplied by the caller.
* Every read and every refusal is audited (`health.inputs.read` / `health.inputs.refused`), without values.
* No configuration currently declares health inputs, so today every clinical request ends in a refusal. That is
  intended: no approved clinical configuration exists.

### 2. Reading and explaining the user's own records: `own_records`, `own_series`, `own_lab_results`

Displaying a user's own authorised data to that user is not a clinical assessment, so it does **not** require an
invented clinical configuration. It requires:

* The signed-in user's own `user_id`, taken from the session. There is no parameter for another user.
* The `personalized_ai` consent, plus the record group's own consent: `health_data_storage` for health records,
  and the lab consents for lab results.
* In production, the `vita_personalization` release gate.

What these functions return:

* Values exactly as recorded, with date, source, `verification_status`
  (for example `copied_from_report_confirmed_by_user`, `user_reported_not_a_confirmed_diagnosis`) and limitations.
* Only confirmed values. Values pending user confirmation are counted, not used.
* An `as_of` date that excludes later values.
* Audit events `health.own_records.read` with counts only.

## Context rules applied by VITA

* **Minimum necessary.** The router decides which record kinds a question needs (for example, blood pressure
  only), and only those are read.
* **Provenance kept.** Every personal item carries its source, date and verification status to the interface.
* **No cross-user data.** Owner-scoped queries are used everywhere (`test_cross_user_isolation`,
  `test_own_series_and_isolation`).
* **Self-reported is not a diagnosis.** History items are labelled as such.
* **Missing is never normal.** Unrecorded items are shown as "not recorded" (`test_missing_is_never_normal`).
* **The user can switch personal context off per message.** When it is off, no record is read.
* Personal data is never sent to the knowledge retriever. Education about a lab test is retrieved by the
  catalogue test *name* only, never with the user's value.

## Regression tests

`tests/health/test_integration.py`:

* `test_forged_approval_context_gets_nothing`
* `test_stored_but_unapproved_configuration_is_refused`
* `test_stale_version_and_checksum_mismatch_are_refused`
* `test_configuration_of_another_consumer_is_not_accepted`
* `test_unauthorized_consumers_are_refused`
* `test_production_is_derived_from_server_config_not_the_caller`
* `test_verified_request_reports_server_derived_mode`
* `test_reads_and_refusals_are_audited`
* `test_own_records_need_no_clinical_configuration`
* `test_own_records_need_personalisation_consent`

## Limitations

**[SPEC]** This is a code-level control reviewed by its author only. It needs an independent security review
before release (`security_review` gate).
