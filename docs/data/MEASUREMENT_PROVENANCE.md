# Measurement provenance (Phase 20, DQ-05)

| Source | Meaning | Verification statement (exact text from `model.VERIFICATION_STATEMENT`) |
|---|---|---|
| `lab_originated` | Value from a digital laboratory report (text layer) | copied from a laboratory report; confirmed by the user; not clinically verified |
| `ocr_extracted` | Value read by OCR from an image or scan | read from an image by text recognition; confirmed by the user; not clinically verified |
| `patient_corrected` | Patient changed the value before or after confirming | corrected by the user; not clinically verified |
| `patient_confirmed` | Patient confirmed the value | confirmed by the user; not clinically verified |
| `self_reported` | Entered by the patient | entered by the user; not clinically verified |
| `device_imported` | Imported from a device | imported from a device; not clinically verified |
| `clinician_recorded` | Recorded as clinician-entered | recorded as clinician-entered; the clinician's identity is not verified by PreventVital |
| `derived` | Calculated by PreventVital | calculated by PreventVital from other records |

Every view carries `clinically_verified: false`. No clinician identity or approval is ever created by this package.
Timestamps: entry, confirmation and correction from the database; sample and measurement dates from the record;
correction versions from `lab_amendments.sequence`.

Fixed in Phase 20: device readings were labelled `device_import` in three places and so received the
self-reported limitation; they now carry the device limitation.
