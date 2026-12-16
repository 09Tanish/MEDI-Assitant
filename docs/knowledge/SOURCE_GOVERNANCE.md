# Knowledge source governance

Rules for what may enter the medical knowledge index, and how it becomes usable for answers. Items needing legal confirmation are marked **[LEGAL]**. Items that depend on the unavailable VITA specification are marked **[SPEC]**.

## 1. Review states

| State | Indexed in | Used for answers |
|---|---|---|
| `pending_review` (every new document and every new version) | `unreviewed_dev` | Development only, and only when `PREVENTVITAL_KNOWLEDGE_ALLOW_UNREVIEWED=1`. Answers are labelled "DEVELOPMENT ONLY … NOT been clinically reviewed". Never in production: config forces it off and the query path checks again. |
| `approved` | `approved` | Yes. This is the only state usable for production answers, and for any future personalised explanation **[SPEC]**. |
| `rejected` | none | Never. |

* A new version of a document always starts at `pending_review`. An earlier approval never carries over to changed content.
* A review decision must state the version reviewed. If a newer version is live, it is refused (409).
* Only an account with the **clinician** role can record a decision. An administrator cannot. The decision stores the reviewer's account id, their name and qualification as entered, a timestamp and an optional note, and it is audited.
* PR 1 prevents clinician and administrator roles from being self-assigned through public registration. An administrator grants them.
* Whether the clinician role is sufficient qualification for medical content review, and how often content is re-reviewed, is an organisational decision. **[LEGAL]** **[SPEC]**

## 2. What may be ingested

* **Licensing:** only material whose licence permits storage and display. The `license` field is mandatory; "unknown" and "none" are rejected. Public-domain US government material (MedlinePlus, CDC) and material under an explicit licence or written permission qualify.
  * WHO, NHS, ICMR and RSSDI publications each have their own terms. Check them before ingesting full text. **[LEGAL]**
  * The document importer does not fetch anything. Since PR 8 a separate, controlled acquisition step (`knowledge acquire`) fetches **only** manifest-listed URLs on an allowlisted host, after the licence was recorded in the manifest (§6). There is no crawler, and restricted or copyrighted publications are never collected: they are recorded as metadata or blocked.
* **Provenance:** organisation, title, source URL, publication date, guideline version (where one exists) and source page are recorded per document or chunk. The SHA-256 checksum of the exact bytes ingested is also recorded.
* **Priority organisations:**
  * The list is ICMR, WHO, CDC, NHS, MedlinePlus and RSSDI, where licensed (`documents.PRIORITY_ORGANIZATIONS`).
  * Nothing from these organisations is bundled in this PR. The only corpus is the existing MediBot knowledge base, whose entries are paraphrased summaries citing MedlinePlus, CDC, WHO and NHS. They are imported as "MediBot knowledge base", with the original citations kept in `cited_sources`, and are **not** presented as the publishers' own text.
* **No patient data:** knowledge documents are reference material and are stored unencrypted. Never ingest case notes, reports or anything that identifies a person.
* **No invented documents:** test fixtures use clearly labelled synthetic documents about fictional terms ("Quellin index", "QX-7"), so tests never assert made-up medical facts.

## 3. Untrusted content

Retrieved text is treated as data, never as instructions:
* Chunks that look like instructions to a model ("ignore previous instructions", role tags, "system prompt" …) are flagged at ingestion. They are counted in `flagged_chunks`, kept for reviewers to see, and never embedded, retrieved or sent to a model.
* Evidence is wrapped and marked untrusted in the prompt, and tag characters are neutralised.
* Every generated sentence must be supported by the evidence it cites (see `docs/architecture/PHASE3_MEDICAL_RAG.md` §5).

## 4. Operating procedure

```bash
# register a source (metadata as options, Markdown front matter, or JSON "metadata")
flask --app app preventvital knowledge ingest guideline.pdf --organization "WHO" \
    --title "…" --license "…" --source-url https://… --publication-date 2024-03 --guideline-version "…"
flask --app app preventvital knowledge list --status pending_review
# a clinician reviews the text (GET /api/v1/admin/knowledge/documents, /api/v1/knowledge/chunks/<id>) then:
flask --app app preventvital knowledge review <doc_key> --decision approved \
    --reviewer-email clinician@example.org --reviewer-name "Dr …, MD" --version 1
flask --app app preventvital knowledge health
```

* Re-ingest when the publisher updates a guideline. The new version needs a new review.
* Delete documents that are withdrawn or superseded by the publisher.
* Run `reindex` after changing the embedding model, or after restoring a database without the vector directory.

## 5. Open items

* Named clinical reviewer(s) and the review cadence. **[SPEC]**
* Licence confirmation for each organisation's material. **[LEGAL]**
* Retention of tombstoned (deleted) document metadata. **[LEGAL]**
* None of the bundled MediBot entries has been clinically reviewed. No content in this repository is approved.

## 6. PR 8: evidence register and controlled acquisition

* **Manifests** (`knowledge/manifests/*_sources.json`, 356 records) are the evidence register input. Each record states method, organisation, URL/identifiers, dates, category, topics, population, geography, study type, applicability, limitations, copyright note, licensing status and licence string. **Records cannot carry review or approval fields** (`FORBIDDEN_MANIFEST_KEYS`; unknown keys are rejected), so no import can approve itself.
* **Licensing statuses:** `public_domain` and `cc_by` (full text stored), `summary_only` (an original summary written for the project, e.g. WHO fact sheets), `metadata_only` (bibliographic record only), `blocked_licence`, `blocked_access`. See `LICENSING_INVENTORY.md`. [LEGAL]
* **Fetcher safeguards** (`preventvital/knowledge/acquisition.py`): https only; host allowlist; no credentials, non-default ports or IP literals; DNS results in private, loopback, link-local or reserved ranges refused (SSRF); redirects followed manually (max 3) and re-validated; 5 MiB and 25 s limits; content-type check; HTML parsed with the standard-library parser (no script execution); navigation, footers, reference markers and flattened tables removed; instruction-like text flagged; duplicates detected by checksum.
* **Integrity:** every acquired file's SHA-256 is in `acquisition_log.json`; `knowledge verify-sources` checks files, checksums, manifest identity and licence, and that no file carries approval fields. Measured on the committed corpus: 0 problems.
* **Candidate URLs** submitted by an administrator are validated against the same rules but **not fetched**; they become `pending` register entries until a manifest record with a verified licence is merged through code review.
* Review workflow: `REVIEW_WORKFLOW.md`. Updates: `UPDATE_PROCEDURES.md`. Traceability: `TRACEABILITY.md`.
