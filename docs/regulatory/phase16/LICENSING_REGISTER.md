# Content and licence register (RG-06)

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

**Freely readable is not free to use.** A licence was recorded only where the publisher states one. As of 2026-12-25.

## 1. Medical texts

| Group | Number | Terms as recorded | May be shown? | Open |
|---|---:|---|---|---|
| Works of US federal institutes | 889 | Public domain, or free with credit | After clinical review | Is US public domain enough in India? NHLBI has no statement of its own |
| Open articles under CC BY | 127 | Free with credit | After clinical review | Is the source card enough as credit? |
| WHO pages | 19 | Protected; only own summaries and links | After clinical review | Is a summary far enough from the original? |
| Bibliographic record only | 18 | No text stored | No | – |
| Blocked by licence | 13 | ESC, KDIGO, ACC, NICE and others: not stored | No | Permission or purchase, if wanted |
| Blocked by access | 10 | AHA, ICMR, NP-NCD and others: not stored | No | Terms of ICMR and the ministry must be read first |
| First chatbot | 78 entries | Own summaries, 2 Dec 2026, of MedlinePlus, CDC, WHO, NHS | After clinical review | Check that no sentence is copied from WHO or NHS |

Single records: [inventory](../../knowledge/LICENSING_INVENTORY.md), [legal questions](../../research/SOURCE_ACCESS_AND_LICENSING.md). **Indian guidance is the largest hole**, because its terms were not confirmed.

## 2. "PDF library"

**There is no library of PDF documents in the repository.** Documents were read, their permitted text was stored as separate records, and the files were not kept. If a collection exists elsewhere, it is not covered here and must not be added before each file has a recorded
permission. The licence of the *PDF software* is a different matter: section 4.

## 3. Pictures, brand, type

| What | Number | Terms | Open |
|---|---:|---|---|
| Medical drawings, CC BY 3.0 | 90 | Credit, link, note of changes | Clinical review |
| Medical drawings, public domain | 2 | Credit kept | Clinical review |
| Medical drawings, CC BY-SA 3.0 or 4.0: `blood-components`, `cell-life-cycle-cancer`, `pneumonia` | 3 | Changed versions keep the same licence | Lawyer: any effect on the page around them? |
| Schematic drawings of My Body, icons in code | – | Own work | Clinical review of the drawings |
| Heart and DNA logo | 1 | Supplied by the owner | Proof of authorship; trade mark search not done |
| Inter typeface; Bootstrap and its icons; Lucide icons | – | OFL 1.1; MIT; ISC. Texts are included or named | – |

**None of the 95 drawings is clinically reviewed; production shows none.** Records: [picture register](../../design/MEDICAL_ILLUSTRATION_REGISTRY.md).

## 4. Software

Read from the installed packages and lock files on 2026-12-25; every version is pinned.

| Part | Licence | Meaning |
|---|---|---|
| **PyMuPDF 2.2** (reads and draws PDF) | **AGPL-3.0 or paid licence of Artifex** | Use over a network can oblige the operator to offer the source. **P0, RG-B11** |
| pymupdf-layout, pymupdf4llm 2.2 | The packages name **no licence**; the first is empty and says its code moved into PyMuPDF 2 | Ask Artifex with the line above |
| psycopg 3 (database) | LGPL-3.0 | Normal use is allowed; keep notice, allow replacement |
| pillow-heif, OpenCV | BSD-3, Apache-2.0; contain LGPL parts | Keep notices |
| tqdm | MPL-2.0 and MIT | Unchanged use is allowed |
| Other Python packages | MIT, BSD, Apache-2.0, PSF, MIT-CMU | Keep notices |
| Shipped web packages (121) | MIT 104, ISC 12, Apache, BSD, 0BSD, OFL | [Notices](../../../frontend/THIRD_PARTY_NOTICES.md) |
| Build-only web packages (167) | Mostly MIT and Apache-2.0; 12 under MPL-2.0 | Not shipped |
| PostgreSQL, Python, Ubuntu packages, Tesseract in the image | Own free licences | One list for the image is missing |

**Not produced yet:** one file with all parts and licences for a release (SBOM). It is reported to be asked for by the July guidance.

## 5. Models and data

| Part | Terms | State |
|---|---|---|
| all-MiniLM-L6-v2 (recognizing emergencies, searching) | Apache-2.0, as its publisher says; pinned by checksum | Data it was trained on not examined |
| Tesseract English data | Apache-2.0 | – |
| RapidOCR, PaddleOCR models | Apache-2.0 on their cards | Optional, not in the release |
| Language model for answers | None approved, none shipped | – |
| SNOMED CT | **Blocked**, no licence | W07 |
| LOINC | Terms allow use with notice; 13 codes unverified | W13 |
| Heart risk equations | Published formulas; articles not reproduced | Lawyer: use of published tables |
| Data sets with patients | None | Agreement and approval before any |

## 6. The repository itself

Public on GitHub, **without a licence**: everybody may look, nobody has permission to reuse. The interface package says "UNLICENSED". The choice is tied to PyMuPDF: publish under AGPL terms, buy a licence, or replace the library and measure the reading of reports
again (AUD-07-008). It also needs the agreement of everybody who wrote parts of it.

## 7. Review, expiry, withdrawal

| Rule | In the software |
|---|---|
| Two independent, verified reviewers for the exact text or picture | Yes, [since #39](../../quality/CLINICAL_GOVERNANCE_CORRECTION.md); not checked by an outsider |
| Approval ends after at most 365 days; a clinician may choose less | Yes; the period is a proposal |
| Change of content ends the approval | Yes, by checksum |
| Withdrawal at once by an authorized person | Yes |
| Withdrawn scientific articles are noticed | Check exists; **no automatic schedule** (W06) |
| Licence recorded before use, checked again when a source changes | At intake yes; later by hand |
| Credit shown with the content | Yes, [notices](../../../frontend/THIRD_PARTY_NOTICES.md) and source cards |

**Rule for third-party material from now on:** no file, picture, component or sentence enters without author, source, licence, date of check and permission for this use. "Found on the internet" is refused.
