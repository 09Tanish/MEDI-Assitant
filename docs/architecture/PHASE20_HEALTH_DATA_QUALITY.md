# Phase 20: Health Data Quality Engine

Status: engineering-complete for review (2026-12-18) on branch `feature/preventvital-phase20-data-quality`,
stacked on PR #17 (start commit `111ab61467ec43aaecbb7d7f2f705e8f0e953b15`). Not merged, not deployed, not
clinically validated. **Data quality is not medical health:** no status in this package diagnoses, scores risk or
says that a clinically unusual value is wrong.

## 1. What was built

| Module (`preventvital/dataquality/`) | Responsibility | Requirements |
|---|---|---|
| `model.py` | Normalized observation view (`lab_view`, `health_view`), validation statuses, provenance, missing states, freshness, method fields | DQ-01, 02, 05, 08, 10, 12 |
| `units.py` + `unit_registry.json` | Versioned UCUM-based registry, Decimal conversions, rounding policy, refusals | DQ-03 |
| `loinc.py` + `loinc_mappings.json` | LOINC mapping assessment and evidence rules | DQ-04 |
| `detection.py` | Cross-report duplicate uploads, duplicate candidates and conflicts | DQ-06, 07 |
| `compatibility.py` | Pairwise comparison readiness and the trend series builder | DQ-09 |
| `readiness.py` | Per-operation eligibility with reason codes | DQ-13 |
| `service.py`, `models.py`, `api.py` | Review decisions, post-confirmation amendments, invalidation, summary, erasure hooks, REST API | DQ-06, 07, 11, 16, 18 |
| `fhir.py` | Internal FHIR R4 prototype on synthetic fixtures only | DQ-14 |

Frontend: `frontend/src/components/DataQuality.tsx`, `frontend/src/pages/DataQualityPage.tsx` (route
`/data-quality`, nav item "Data Quality").

Database: migration `0015_health_data_quality` (head was 0014) adds `dq_review_items`, `dq_review_decisions` and
`lab_amendments`. Free-text and record columns are encrypted and listed in `cli.rotation_targets()`.

## 2. Pre-implementation audit (Stage A) – findings acted on

1. **Unverified conversions in trends (fixed).** The trend builder converted values with catalogue factors still
   `PENDING_REVIEW` (for example glucose mmol/L × 18.016). It now uses `compatibility.series`, which converts only
   exact UCUM relations; other points are listed with `unit_conversion_not_verified` and not joined. HAZ-050.
2. **Device provenance label mismatch (fixed).** `device_import` vs `device_imported` in three places meant device
   readings carried the self-reported limitation. Corrected in `health/integration.py`, `vita/tools.py`,
   `vita/service.py`.
3. **No correction after confirmation (added).** Corrections were possible only during `review_required`. Phase 20
   adds amendments with optimistic concurrency and full history (`lab_amendments`).
4. **Within-report duplicates** were already blocked at confirmation; Phase 20 adds cross-report detection.
5. **Documented, not changed:** the catalogue aliases `iu/l` to `U/L` (the registry keeps `[IU]/L` and `U/L`
   never-equivalent and reports the alias as a mapping limitation); the health catalogue converts kPa→mmHg with
   760/101.325 where UCUM gives 133.3220 Pa per mmHg (≈3 ppm difference).

## 3. Data flow

```
confirmed lab observations ──► lab_view (original | current | identity | provenance | dates | method | history)
                                   │
                    detection.detect ──► groups (duplicate_upload | duplicate_candidate | conflict)
                                   │          + appended patient decisions ──► effective exclusions
                                   ▼
readiness.filter_rows(op) ──► Vital Score, Risk, Programs (filter)     critical notices: NOT filtered
readiness.annotate        ──► VITA context, report statistics (annotate only)
compatibility.series      ──► My Trends (exact conversions only)
```

Emergency detection is unchanged and runs before any health-data retrieval (verified by
`tests/vita/test_vita.py::test_emergency_comes_first_and_bypasses_everything`).

## 4. API (`/api/v1/data-quality/…`, signed-in users, lab consents required, rate limit `data_quality`)

| Method and path | Purpose |
|---|---|
| GET `summary` | Counts, readiness per operation, incompatible histories, vitals section |
| GET `observations?status=` | Normalized confirmed results |
| GET `observations/<id>/history` | Original, current and every version |
| POST `observations/<id>/amendments` | Correct value, unit, test, date or printed range (reason and `expected_version` required) |
| GET `review` / POST `review/<group_id>/decision` | Review queue and appended decisions |
| GET `trends/<test_id>` | Compatibility-aware series |
| GET `units`, GET `terminology` | Reference data only (no personal data) |

Another user's identifiers read as 404; errors name fields, never values.

## 5. Requirement status

See `docs/quality/REQUIREMENTS_TRACEABILITY.md` (REQ-079 to REQ-096). All DQ requirements are implemented and
technically verified except **DQ-15 (SNOMED CT), which is blocked** on licence evidence (W07 open), and these
partial items:

* DQ-04: no LOINC code is verified (loinc.org refused automated access; 12 candidates, 1 method-specific).
* DQ-14: ABDM-shaped output exists, but no IG validation was run and no conformance is claimed.
* DQ-12: method fields are preserved where captured (vital signs: device, position, site, context). The lab
  extraction pipeline does not capture assay or specimen from reports, so **every** laboratory result has
  `method.status = not_recorded` (fasting status is carried only by the test identity, e.g. `glucose_fasting`).
  Nothing is inferred; a rule that requires a method gets `uncertain`.

## 6. Limits

No clinical validation, no regulatory approval, no production readiness claim. Synthetic data only in tests and the
benchmark. Clinical biochemist review of conversions and LOINC mappings is outstanding
(`docs/standards/LOINC_REVIEW_WORKSHEET.md`).
