# Medical illustration registry (Phase 12, §8–§9)

| Item | Location |
|---|---|
| Source records (edited by hand) | `assets/illustrations/sources.json` |
| Original files, exactly as downloaded (never modified) | `assets/illustrations/originals/` |
| Web copies served same-origin | `static/illustrations/` (no hotlinks) |
| Registry read by the app (generated) | `frontend/src/illustrations/registry.json` |
| Build and check tool | `tools/illustrations.py` (`--check` runs in the test suite) |
| Tests | `tests/test_illustrations.py` |

Each record holds: asset id, original source page, direct download URL, full-resolution URL, Wikimedia SHA-1 of the
full-resolution original, creator, licence and licence URL, attribution, modification permission, SHA-256 of the
downloaded original, SHA-256 of the served copy, a description of the changes, medical topics, associated
biomarkers, local path, alternative text and clinical review status.

## Registered assets (acquired 2026-12-17)

| Id | Illustration | Creator | Licence | Biomarkers | Original SHA-256 | Served SHA-256 |
|---|---|---|---|---|---|---|
| red-blood-cells | Red blood cells (Blausen 0761) | BruceBlaus (Blausen Medical) | CC BY 3.0 | hemoglobin | a61026278e03… | 2f32e43577c1… |
| pancreas | Anatomy of the pancreas (Blausen 0698) | BruceBlaus (Blausen Medical) | CC BY 3.0 | hba1c, glucose_fasting | 9c57a267e31e… | 3a95607fd251… |
| artery-wall | Structure of an artery wall (Blausen 0055) | BruceBlaus (Blausen Medical) | CC BY 3.0 | cholesterol_total, ldl, hdl, triglycerides | 6903de85dd1b… | eab4924bd1b9… |
| kidney | Kidney anatomy (Blausen 0592) | BruceBlaus (Blausen Medical) | CC BY 3.0 | creatinine | 3b0576e93723… | 1cfc578fa931… |
| liver | Position of the liver (Blausen 0616) | BruceBlaus (Blausen Medical) | CC BY 3.0 | alt, ast | eb280c68708b… | 85cb1ad49878… |
| heart | Anatomy of the heart (Blausen 0462) | BruceBlaus (Blausen Medical) | CC BY 3.0 | — (topics: blood pressure, heart rate) | ea943525270b… | 2c58cdc15ad5… |
| thyroid | Thyroid and parathyroid glands | U.S. NCI SEER Program | Public domain | tsh | 49717d2a4087… | 7575f8404c40… |
| bone | Compact and spongy bone | U.S. NCI SEER Program | Public domain | vitamin_d_25oh | 021654c69152… | 47a747f9df5a… |
| blood-components | Components of a blood sample (SVG) | MesserWoland, after a NCI SEER image | CC BY-SA 3.0 | vitamin_b12 | 98fdf7bd721b… | 759cf0be408c… |

Full checksums are in the registry. Blausen attribution, as the source requests: Blausen.com staff (2014). "Medical
gallery of Blausen Medical 2014". WikiJournal of Medicine 1 (2). DOI:10.15347/wjm/2014.010. ISSN 2002-4436.

## Adaptation (§9)

* **Raster images:** resized to at most 720 px and re-encoded as WebP, which also drops embedded metadata. Image
  content is unchanged. The served set is 256 KB in total; originals are 2.6 MB.
* **SVG (blood components):** sanitized. Only the black leader lines, arrowheads and label text were recoloured to
  PreventVital navy (#101828), on an explicit list of element ids. The plasma, white-cell and red-cell layer
  colours, which carry meaning, are unchanged and checked. A `viewBox` was added for responsive scaling. As required by
  CC BY-SA 3.0, the modified file is shared under the same licence.
* **Backgrounds:** illustrations sit on a pale-blue tile (`bg-brand-pale-blue`). Anatomical structures and
  medically meaningful colours are never recoloured. `recolour_svg` refuses any target colour outside the brand
  palette and any element id that does not exist.
* **SVG safety (`sanitize_svg`):** rejects DOCTYPE and ENTITY declarations and non-SVG roots. It removes `<script>`,
  `foreignObject`, animation and `set` elements, event-handler attributes, external `href`/`xlink:href` (only
  in-document `#ids` and base64 raster data are kept), `@import`/`url(http…)`/`javascript:` in styles, processing
  instructions, `<metadata>` and editor namespaces (Inkscape, Sodipodi, RDF). Tests use a hostile SVG.

## Display rules

* Every illustration is `kind: anatomical` and `clinical_review_status: not_reviewed`. The app labels each one
  "Illustration only: not clinically reviewed" and shows the creator, licence link, source link and "Adapted for
  this app" (with the change described). None is presented as approved medical education. `validate()` refuses
  `approved` without a clinical review record. Clinical review is a Phase 18 responsibility.
* Alt text describes what is drawn, not a diagnosis.
* Used in: the "What it measures" tab of each result card on My Reports, the per-test view on My Trends, and blood
  pressure and heart rate on My Trends (heart).

## Sources considered and not used

| Source | Outcome |
|---|---|
| Servier Medical Art (smart.servier.com) | Licence CC BY 4.0 (would be suitable). **Not downloaded:** the site's terms of use state "Not use automated methods (bots, scrapers, etc.) to access or download Site Content". Three pages were read (one search, one image page, the terms) before this was found. Servier images on Wikimedia Commons could not be located without Commons search, which was unavailable (busy or rate-limited) during the build. **Action:** a person can download chosen Servier images manually and add them to `sources.json`. The tool then records, sanitizes and registers them. |
| OpenStax *Anatomy and Physiology 2e* | The repository (github.com/openstax/osbooks-anatomy-physiology) and its collection metadata license the book under **CC BY-NC-SA 4.0**. Non-commercial terms are not compatible with possible commercial use of PreventVital, so it was not used. [LEGAL] |
| CDC PHIL | Mostly photographs and micrographs; nothing needed for the current biomarker set. Not used |
| unDraw, Storyset, SVG Repo | Hosts were not reachable from the build environment. Decorative imagery uses Lucide icons (ISC, already a dependency) and brand tiles instead |
| Wikimedia full-resolution files | Rate-limited from the build environment's shared IP (HTTP 429). Wikimedia's error page asks clients to use standard thumbnail sizes. The **standard thumbnail renditions** (250/500/960 px) were downloaded instead, and each record keeps the full-resolution URL and Commons SHA-1 for provenance |


## Phase 18: library expansion and clinical review preparation (2026-12-17, §16–§17)

### Audit of the 9 Phase 12 assets

* All 9 have complete records: source page, download URL, creator, licence, attribution, original checksum, web
  checksum, alt text and topics.
* Licences are CC BY 3.0, CC BY-SA 3.0 or public domain.
* The originals are in git.
* None is clinically reviewed.
* One (`blood-components`, decorative background only) is recoloured under the record's explicit element list.

No defect was found.

### Expansion: 9 → 95 assets

86 illustrations from the **Blausen Medical gallery on Wikimedia Commons** were added:
* **Licence:** 84 CC BY 3.0 and 2 CC BY-SA 4.0. Each was verified from the Commons API `extmetadata` on
  2026-12-17, not assumed.
* **Content:** 70 anatomical, 15 procedural (angioplasty, CABG, dialysis, ICD, pacemaker, ECG, cardioversion and
  others) and 1 decorative (glucose molecule). They cover the Tier 1 cardiovascular and metabolic topics, CKD,
  cancers, respiratory, neurological and musculoskeletal conditions.
* **Attribution:** the citation format Blausen requires ("Medical gallery of Blausen Medical 2014", WikiJournal of
  Medicine, DOI 10.15347/wjm/2014.010), recorded per asset.
* **Colours unchanged.** No anatomical, procedural or emergency image was recoloured.
* **Web copies:** WebP at 720 px maximum. Re-encoding drops embedded metadata. No new SVGs were added, so the SVG
  sanitiser applies only to the existing asset.

**Originals.** The 86 originals (50 MB) are kept outside git (`original_storage: "external"`). Each record pins the
download URL, the original's sha256, the Commons sha1 of the full-resolution file and the committed web copy's
`web_sha256`. To rebuild or re-verify, run
`ILLUSTRATION_ORIGINALS_DIR=… python tools/illustrations.py --verify-originals`. [SPEC] The repository owner may
prefer Git LFS for the originals.

**Alt text** for the 86 was drafted from the source description. It is marked
`alt_text_status: draft_from_source_description` and needs checking.

### Sources assessed, not used in Phase 18 (corrected in Phase 18A)

| Source | Reason |
|---|---|
| Servier Medical Art (smart.servier.com, stated licence CC BY 4.0) | **Blocked for automated acquisition.** Its terms of use forbid automated methods (bots, scrapers) to access or download site content (found in Phase 12, see above). The §16 discovery links (`?s=heart`, `?s=kidney`, …) were therefore **not** resolved by tool: doing so would itself be automated access. As §16 directs, a permitted alternative was used instead (86 Blausen Medical images, CC BY 3.0, via Wikimedia Commons). **Owner action:** request permission from Servier for tool access, or have a person download chosen images by hand and add them to `sources.json`; the tool then verifies, sanitises and registers them |
| OpenStax | *Anatomy and Physiology 2e* is licensed **CC BY-NC-SA 4.0** (Phase 12 check of the book's repository metadata). Non-commercial terms do not fit possible commercial use of PreventVital, so it was not used [LEGAL]. Other OpenStax books carry their own licences and would need a per-book and per-figure check |
| CDC PHIL (public domain) | Assessed in Phase 12: mostly photographs and micrographs, nothing needed for the current topics. Not used |
| unDraw, Storyset, SVGRepo | Decorative or icon sources, not needed for medical content. Not adopted; any use needs a per-asset licence check |

### Education-to-illustration mapping (Phase 18 §19, completed in Phase 18A)

Condition education pages (`/knowledge`, topic detail) now show the matching governed illustration through the
existing `MedicalIllustration` component, looked up by knowledge condition id. Biomarker education cards already
did this by test name (Phase 12). To make condition ids match, 15 tags were **added** (none removed) to
illustration `topics` where a tag is the same concept under another name: `sudden_cardiac_arrest` →
`cardiac_arrest`, `myocardial_infarction` → `heart_attack`, `dyslipidaemia` → `dyslipidemia`,
`peripheral_artery_disease` → `peripheral_arterial_disease`, `aortic_aneurysm` → `aortic_disease`,
`parkinsons` → `parkinsons_disease`, `endometrial_cancer` → `uterine_cancer`, `diabetic_retinopathy` →
`diabetes_complications`, and the deep-vein-thrombosis image → `venous_thromboembolism`. Conditions reachable
from an illustration: **33 of 88** (24 before). Topical links that need clinical judgement (e.g. a red-blood-cell
image for anaemia) were **not** added; they are left to the illustration review. The release policy is
unchanged: unreviewed images are hidden in production and labelled in research builds. Tests:
`tests/test_illustrations.py::test_phase18_condition_topics_use_knowledge_condition_ids` and
`frontend/src/test/phase13.test.tsx` ("Phase 18 condition topics map to illustrations").

### Isolation and review

* **None of the 95 is clinically reviewed.** Production keeps `ILLUSTRATION_POLICY=off`: no illustration is served
  in production until it is reviewed.
* **Review package:** `knowledge/review/packages/medical_illustrations.json`. It contains 95 items, 22 flagged
  emergency-relevant (all procedural images plus emergency topics), each with licence, attribution, alt text,
  topics and five reviewer questions.
* **Recording decisions:** through assurance review items (type `illustration`, two reviewers), then a
  `clinical_review_record` in `sources.json`. An "approved" status without a record is rejected by
  `tools/illustrations.py`.
