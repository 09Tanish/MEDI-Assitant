# Medical source registry (Phase 18, §10–§12)

Status: **every source is pending clinical review.** Nothing in the registry is reviewer-approved or clinically
approved. Indexed content is not clinically validated content.

## 1. Where the registry lives

The existing registry is reused; Phase 18 adds fields, not a parallel registry.

| Record | Location | Contents |
|---|---|---|
| Source manifest (one record per source) | `knowledge/manifests/*.json` (Phase 18: `phase18_india_sources.json`, `phase18_research_sources.json`, `phase18_cancer_sources.json`) | id, title, organisation, URL, DOI / PMID / PMCID, publication date, version, licence status, permission basis, permitted use, evidence type, population, geography, condition topics, limitations, audience, guideline series, supersedes, condition scope |
| Acquisition log | `knowledge/manifests/acquisition_log.json` | retrieval date, status, original checksum (sha256 of the bytes fetched), processed checksum (sha256 of the corpus file), page count, flags |
| Corpus document | `knowledge/corpus/<category>/<source_id>--<slug>.json` | the processed text with section headings, plus all metadata in `metadata.extra` |
| Database evidence register | `knowledge_sources` table (`sync_register`) | licence, review status, provenance; CHECK constraint extended by migration 0013 |
| Review status | knowledge registry (`knowledge_documents.review_status`) | `pending_review` for all 987 active documents |

**Per-source fields (§12).** `verify_corpus` (run by `tools/evidence_lifecycle.py report`) checks every acquired
file against its manifest identity, licence and logged checksum.

| §12 field | Where it is recorded |
|---|---|
| ID | `source_id` |
| Title | `title` |
| Organisation | `organisation` |
| URL | `url` |
| DOI / PMID | `doi`, `pmid`, `pmcid` |
| Dates | `publication_date`; retrieval date in the log |
| Version | `version` / `guideline_series` |
| Licence and permitted use | `licensing_status` + `permission_basis` |
| Evidence type | `evidence_type` |
| Population, geography, condition | `population`, `geography`, `topics` |
| Dimensions | condition profiles (`profiles.py`) |
| Limitations | `limitations` |
| Review status | registry |
| Original and processed checksums | acquisition log |

## 2. Phase 18 acquisitions

Retrieved 2026-12-17. 100 new corpus documents; 4 sources blocked and recorded with their reasons.

| Group | Documents | Publisher | Licence basis | Audience |
|---|---|---|---|---|
| ICMR Standard Treatment Workflows (STW) | 37 | Indian Council of Medical Research / DHR | `reuse_permitted`: ICMR website terms (reproduction free of charge, accurately, with prominent acknowledgement, not in a misleading context). [LEGAL] confirm the terms cover PDFs marked "© ICMR/DHR" | clinician |
| ICMR guidelines and consensus documents | 10 (T2DM 2018, T1DM, INOSA 2014, 7 cancer consensus documents) | ICMR | `reuse_permitted` (same terms) | clinician |
| NHM NP-NCD training modules (medical officer, programme manager) | 2 | National Health Mission, MoHFW | `reuse_permitted`: NHM copyright policy | clinician / public_health |
| NCI PDQ patient pages (treatment and prevention) | 24 | US National Cancer Institute | `public_domain` (PDQ text is free to use; images are not used) | patient |
| PMC open-access research articles | 27 | Various journals | `cc_by` (verified per article from the PMC OA licence field at acquisition) | research |

**Blocked**

| Source | Reason |
|---|---|
| `icmr_consensus_gastric_cancer` | PDF larger than the 16 MB limit |
| `nhm_rbsk_diabetes_children_2026` | PDF larger than the 16 MB limit |
| `icmr_website` (index pages), `icmr_nin_dietary_guidelines` | Pre-existing blocked records; not retried |

**Hosts.** These hosts were approved for this environment but not used:
* 403: ncdc.mohfw.gov.in, ginasthma.org, cpr.heart.org
* 406: csi.org.in, kdigo.org
* 302: ctri.nic.in, heart.org
* Not used because of licence: www.nice.org.uk, www.escardio.org (guideline full text is copyrighted; no permission)
* Not used because a registration is not evidence of effectiveness (§11): clinicaltrials.gov; ctri.nic.in is also unreachable
* Not used because no permitted full text was found: rssdi.in, iapindia.org

No paywall or access restriction was bypassed.

## 3. Source quality breakdown (Phase 18 additions)

| Evidence type | Documents |
|---|---|
| National clinical treatment workflow (ICMR STW) | 37 |
| National clinical guideline or consensus document (ICMR) | 10 |
| National programme training manual (NHM NP-NCD) | 2 |
| Government patient education (NCI PDQ) | 24 |
| Peer-reviewed research (PMC CC BY): reviews, cohorts, cross-sectional and registry studies | 27 |

By geography: India 53, United States 26, global 13, South Asia 5, mixed 3.

## 4. Applicability (§9)

International guidance is **not** applied automatically to Indian patients.

* Every source records its `geography` and `population`.
* Answers that cite population studies carry the existing note that population figures are not individual risk.
* Numeric thresholds that differ between Indian and international sources become **conflict candidates** for
  clinician review (`EVIDENCE_LIFECYCLE.md` §5). They are never resolved automatically.
* Examples: blood-pressure diagnostic threshold (US 130/80 vs ICMR 140/90), Asian BMI cut-offs (23/25 vs 25/30),
  waist cut-offs, HbA1c targets.

## 5. Permissions still needing a decision

* [LEGAL] ICMR STWs carry "© ICMR/DHR, MoHFW". The ICMR site terms permit reproduction with acknowledgement, but the
  PDFs themselves do not state a licence. Confirm before any production use.
* [LEGAL] NHM training modules: same question for the module PDFs.
* NCI PDQ: free to use; NCI asks that PDQ be identified as the source and that the text not be presented as NCI
  endorsement. The attribution is carried in each document's metadata.
