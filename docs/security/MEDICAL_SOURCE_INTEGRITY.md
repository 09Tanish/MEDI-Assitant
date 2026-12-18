# Medical source integrity and poisoning defences (Phase 18B, I06, I13)

Status: **implemented and technically verified.** This is engineering verification, not a penetration test, and it
is not a claim of production-grade security.

## Controls

| Threat | Control | Where | Test |
|---|---|---|---|
| A corpus file altered after acquisition | integrity manifest: original-download SHA-256, processed-file SHA-256, ordered chunk-text hashes per file, and a self-hash over the manifest; `verify()` reports modified / added / removed files and chunk drift; `quarantine_altered()` excludes altered sources from retrieval until re-verified | `preventvital/knowledge/integrity.py`, `knowledge/lifecycle/integrity_manifest.json` | tamper, quarantine, invalid-manifest tests |
| A tampered manifest | the self-hash must verify, otherwise the manifest is rejected | `integrity.py` | `test_phase18b_governance.py` |
| Index drift | `index_integrity(s)` re-hashes every chunk stored in the registry; chunk ids derive from text hashes | `integrity.py` | |
| Prompt injection inside documents | instruction-like text is flagged at ingestion and never retrieved (`INSTRUCTION_PATTERNS`, `FLAG_INSTRUCTION`) | `documents.py`, `service.py` | poisoning test with injected instructions |
| Retracted / withdrawn evidence | quarantine and eligibility filter (see RETRACTION_MONITORING.md) | `eligibility.py` | |
| Duplicate or near-duplicate sources | exact text, MinHash near-duplicate, DOI/PMID/PMCID, processed-file hash; optional semantic candidates (cosine ≥ 0.95). **Review only: nothing is deleted automatically**, least of all on embedding similarity | `integrity.py`, `lifecycle.py` | duplicates-review-only test |
| SSRF during acquisition | host allow-list, scheme check, DNS resolution with private-address rejection, redirect re-validation, size and time limits | `acquisition.py` | existing PR 8 tests |
| Unsafe file parsing | size, type and entity limits; PDF size cap (16 MB global; per-record bounded exception below); HTML parsed without scripts | `acquisition.py`, `documents.py` | |
| Malicious SVG | `sanitize_svg` rejects DOCTYPE/ENTITY and non-SVG roots and strips scripts, event handlers, external references and animation | `tools/illustrations.py` | `--verify-originals` in CI |
| Retrieval of ineligible content | one eligibility decision per source, recomputed from a file signature on every retrieval; the signature is part of the retriever cache key | `eligibility.py`, `service.py` | |

Current state: integrity manifest covers **931** corpus files; `tools/evidence_intelligence.py integrity` on
2026-12-18 verified all 931 with 0 modified, 0 added, 0 removed and no chunk drift. Duplicates: 1 exact pair (review
only), 0 identifier, 0 near.

## Bounded oversized-PDF exception (CHG-2026-009)

Two Indian guidance PDFs exceed the 16 MB global limit: RBSK *Diabetes in children* 2026 (30.3 MB, 172 pages) and the
ICMR gastric-cancer consensus (26.1 MB, 76 pages). The global limit was **not** raised. A source record may carry
`pdf_max_bytes` (≤ 32 MiB ceiling), a `pdf_pages` range and a mandatory `pdf_exception_reason`; the validator allows
this only for `pdf_document` records and only with both a page range and a reason. Both documents were acquired
under that bounded exception and are `candidate` guideline versions, excluded from retrieval until approved.

## Dependency reassessment: chromadb and orjson

`pip-audit -r requirements.txt` on 2026-12-18: the same four chromadb advisories (Chroma **server** HTTP API and
server authorisation) and four orjson advisories (buffer handling) recorded in DEPENDENCY_ADVISORIES.md. No fixed
version is published; chromadb 1.5.9 and orjson 3.13.0 are the newest releases. PreventVital uses chromadb in embedded
mode (no Chroma server is exposed) and never passes user-controlled strings to orjson. The Phase 10 assessment
(low, not zero) is unchanged. Re-check when a fixed release appears.

## Residual risks

* An attacker with write access to the repository can change both a file and the manifest; the manifest protects
  against accidental and out-of-band changes, not a compromised maintainer. Signed commits or an external manifest
  store would be needed for that [SPEC].
* `INSTRUCTION_PATTERNS` is a pattern list; novel injection phrasing may pass. The extractive answer path limits
  impact because it never executes retrieved text as instructions.
