# Dependency advisories

## Current state (audit package 6, 2026-12-24)

| Package | Advisory | Fixed release | Can it be reached? | Remaining risk |
|---|---|---|---|---|
| Pillow 13.0.0 | CVE-2026-137940, ImageMath with crafted TIFF pixels | none (13.0.0 is the newest) | Judged no: ImageMath is not used, and only the PNG, JPEG and HEIF decoders are enabled (`labs/files.PILLOW_FORMATS`). Uploaded files are read in the report worker with limits on time and memory | Low by the developer's analysis, **not zero**. Pillow opens files from users |

**ChromaDB and orjson are gone.** Their eight advisories (four each, two of them critical) had no fix. PreventVital used ChromaDB only to find similar vectors among about 22,000, so the vectors are
now a table of the application database, compared exactly with NumPy (`knowledge/vectorstore.py`). 59 of 123 locked packages left with it. The answers on the frozen question sets are the same or
one better; the search became faster (`docs/architecture/OPERATIONS_PACKAGE6.md`).

`tools/check_advisories.py` still fails CI on any advisory outside the reviewed list, on an entry past its review date (2027-03-31) and when a fix appears. The list now has one entry. **It was accepted by
engineering only; an independent security reviewer has to confirm it.** The rest of this page is the earlier history.

---

## Dependency advisories: chromadb and orjson (Phase 10, §21)

Status on 2026-12-17. Source: `pip-audit` (recorded in `docs/security/scan_results_phase9b.json` and re-checked
with `pip index versions` on this date). This document records the exposure analysis. **It is not a security
certification.** **[SPEC]** A security reviewer must confirm it before release.

## Installed versions

| Package | Installed | Latest on PyPI (2026-12-17) | Why it is installed |
|---|---|---|---|
| chromadb | 1.5.9 | 1.5.9 | Vector index for the medical knowledge RAG (`preventvital/knowledge/vectorstore.py`). `requirements.txt`: `chromadb>=1.0,<2` |
| orjson | 3.13.0 | 3.13.0 | Transitive dependency of chromadb only. PreventVital's own code uses the standard `json` module (`grep -rn orjson preventvital chatbot app.py` finds nothing). |

No fixed release of either package exists. Upgrading is not possible today.

## Advisories

| ID | Package | Summary (from the advisory) | Affected component |
|---|---|---|---|
| CVE-2026-45829 / GHSA-f4j7-r4q5-qw2c | chromadb | Pre-authentication code injection: a model repository with `trust_remote_code` sent to the server's `/api/v2/...` collection endpoint | Chroma **server** HTTP API |
| CVE-2026-45833 / GHSA-36p7-vc44-83pf | chromadb | Same class of flaw for authenticated callers | Chroma **server** HTTP API |
| CVE-2026-45831 / GHSA-xph7-9rjv-w5fr | chromadb | `SimpleRBACAuthorizationProvider` does not scope permissions to a tenant, database or collection | Chroma **server** authorisation |
| CVE-2026-45830 / GHSA-2wm9-hf6c-p5cr | chromadb | Missing authorisation lets any authenticated user read or modify any tenant's collection | Chroma **server** authorisation |
| CVE-2026-111186 / GHSA-gxwc-9pfr-x84p, CVE-2026-111189 / GHSA-xx49-6mph-j9xm, CVE-2026-111182 / GHSA-8w9h-qcf8-jg86, CVE-2026-120506 / GHSA-x24x-6cph-g679 | orjson | Buffer-handling flaws in `orjson.dumps()` (attacker-controlled strings in lists or tuples) and `orjson.loads()` (non-contiguous `memoryview`) | Any caller of orjson that serialises attacker-controlled strings, or parses attacker-supplied buffers |

## Exposure in PreventVital

**chromadb.** The four advisories concern the Chroma *server*. PreventVital has two vector-store modes:

* `chroma-persistent` (the default): an embedded `PersistentClient` inside the Flask process. No Chroma HTTP
  server runs and no Chroma port is opened. The server-side code paths named in the advisories do not run.
* `chroma-http`: an `HttpClient` that talks to a separately run Chroma server. That server would be exposed to
  all four advisories.

**What is sent to Chroma.** IDs, embeddings and metadata for chunks of the admin-ingested corpus
(`ChromaVectorStore.upsert`), and query *embeddings* computed by the server (`query_embeddings=`). User question
text, conversation text and health records are never sent to Chroma. Personal VITA conversations are stored in
PostgreSQL (encrypted) and never enter the knowledge index (test
`tests/vita/test_vita.py::test_conversations_never_enter_the_knowledge_index`).

**orjson.** It is reachable only through chromadb's own serialisation. In embedded mode, the data chromadb handles
is limited to the items above: server-computed numbers plus metadata from documents an administrator ingested.
No user-controlled string reaches orjson through PreventVital code.

## Mitigations in place

1. **Production refuses `chroma-http` (new in Phase 10).** `validate_config` raises `ConfigError` when
   `PREVENTVITAL_KNOWLEDGE_VECTOR_STORE` is anything other than `chroma-persistent` in production. Test:
   `tests/foundation/test_phase10_hardening.py::test_chroma_server_mode_is_refused_in_production`.
2. No Chroma server is part of any deployment instruction. Development may still use `chroma-http` against a
   private local server.
3. Knowledge ingestion and index modification are restricted to administrators (Phase 8), so corpus metadata is
   not user-controlled.
4. Anonymised telemetry is off, and `allow_reset=False`.
5. CI runs `pip-audit` on every push (the `security` job) and prints the findings.

## Remaining risk

* **Low, not zero.** An undisclosed flaw in embedded-mode code paths, or an orjson flaw triggered by administrator
  content, cannot be ruled out until fixed releases ship.
* Until Phase 24 the pip-audit step reported but did not fail CI. See the re-check below.

## Upgrade plan and release implications

* When chromadb or orjson publishes a fixed release: bump `requirements.txt`, run the full suite including
  `PREVENTVITAL_TEST_REAL_EMBEDDINGS=1 tests/knowledge/test_evaluation.py`, record a change-control entry, and
  update this file.
* **Release implication:** a production release may proceed only with the embedded store (enforced in code), and
  with a security reviewer's sign-off on this analysis (`security_review` gate in `governance/release_gates.json`).
  **[SPEC]** If the reviewer does not accept the residual risk, an alternative vector store must be evaluated.

## Phase 13 reassessment (2026-12-17)

`pip-audit -r requirements.txt` on 2026-12-17: 9 entries, which are 8 distinct advisories (chromadb PYSEC-2026-311
is listed twice). chromadb 1.5.9 and orjson 3.13.0 are still the latest releases; none of the 8 has a fixed version.
All four orjson advisories are now named in the table above (PYSEC-2026-4403..4406).

What changed in Phase 13:

* The release-candidate container uses the embedded store only. No Chroma port is exposed and production still
  refuses `chroma-http` (`tests/foundation/test_phase10_hardening.py::test_chroma_server_mode_is_refused_in_production`).
* Production now also refuses every knowledge model provider other than `none` and the legacy Ollama switch, so
  no model output, and no user text sent to a model, passes through chromadb or orjson in production.
* The knowledge corpus in a deployment is loaded by an administrator from the repository (`import-corpus`), so the
  metadata reaching orjson is repository content, not user input.

Conclusion unchanged: exposure in the supported production configuration is limited to code paths that the
advisories do not describe, plus administrator-controlled content. Residual risk is low, not zero. Release still
requires the security reviewer's sign-off (`docs/security/RELEASE_SECURITY_REVIEW.md`, finding S13-10).

## Phase 13 final verification: advisory-by-advisory table (2026-12-17)

**Sources.** Severities and CVSS vectors come from the OSV records of the GitHub advisories
(`osv-vulnerabilities.storage.googleapis.com/PyPI/<GHSA>.json`, fetched 2026-12-17). PyPI's vulnerability data, fetched
the same day, confirms the IDs and that no fixed version is listed. OSV publishes **no severity** for the four orjson
advisories (their GHSA records were not available from OSV; the PYSEC records carry no score). Their severity column
says so; the assessment beside it is this project's own, not a published score. `chromadb 1.5.9` and `orjson 3.13.0`
are the latest releases on PyPI, so **no safe upgrade exists** for any of the eight.

**How exposure was checked.**
1. Static: in `chromadb`, `orjson` is called only in `chromadb/server/fastapi/` (the Chroma HTTP server) and in
   `chromadb/api/{fastapi,async_fastapi,base_http_client}.py` (the HTTP client). In `torch` it is used only by the
   profiler trace writer. PreventVital's own code does not import orjson.
2. Runtime: with `orjson.dumps` and `orjson.loads` wrapped to count calls, the embedded (persistent) Chroma client
   opened a copy of the 10,180-chunk synthetic demo index, counted, read, ran a filtered vector query and added an
   entry: **0 orjson calls** (`$scratch/p13/orjson_probe2.py`; output recorded in
   `docs/evaluation/phase13_final_verification.json`). A knowledge search through `KnowledgeService` likewise made 0 calls.
3. Configuration: production refuses `chroma-http` (`validate_config`), so neither the Chroma server nor its HTTP
   client runs in the supported configuration; the container exposes only the application port.

| ID (aliases) | Package and version | Published severity | Exposure in supported production configuration | Patched version | Mitigations | Residual risk | Release-blocking? |
|---|---|---|---|---|---|---|---|
| GHSA-f4j7-r4q5-qw2c (CVE-2026-45829, PYSEC-2026-311): pre-authentication code injection through `trust_remote_code` in the collections endpoint | chromadb 1.5.9 | **Critical** (CVSS 3.1 AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H) | None reachable: the vulnerable endpoint belongs to the Chroma HTTP server, which is never started; production refuses `chroma-http` | None published | Embedded client only; config refusal; no Chroma port; embedding model loaded locally from a fixed name | Low: a future configuration change could re-expose it; the refusal is tested | Not blocking **for the embedded configuration**, subject to security-reviewer sign-off (S13-10). **Blocking** for any deployment that runs a Chroma server |
| GHSA-36p7-vc44-83pf (CVE-2026-45833, PYSEC-2026-3814): authenticated code injection with UPDATE_COLLECTION | chromadb 1.5.9 | **Critical** (CVSS 4.0 AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H) | None reachable: server endpoint only | None | As above | Low | As above |
| GHSA-2wm9-hf6c-p5cr (CVE-2026-45830, PYSEC-2026-3813): missing tenant authorisation | chromadb 1.5.9 | **High** (CVSS 3.1 AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H) | None: single embedded tenant, no Chroma authentication layer in use | None | Embedded client; no multi-tenant Chroma | Low | As above |
| GHSA-xph7-9rjv-w5fr (CVE-2026-45831, PYSEC-2026-3815): SimpleRBAC ignores the resource scope | chromadb 1.5.9 | **High** (CVSS 3.1 AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H) | None: the RBAC provider is a server feature and is not configured | None | As above | Low | As above |
| PYSEC-2026-4404 (CVE-2026-111186, GHSA-gxwc-9pfr-x84p): heap overflow in `dumps()` of lists of strings and numbers | orjson 3.13.0 (via chromadb) | **Not published** by the sources reachable here. Project assessment: memory corruption, potentially high where attacker data reaches `dumps()` | None observed: 0 calls on the embedded path; callers are the Chroma server and HTTP client | None | As above; PreventVital does not call orjson | Low | Not blocking for the embedded configuration, subject to sign-off |
| PYSEC-2026-4405 (CVE-2026-111189, GHSA-xx49-6mph-j9xm): use after free in `loads()` of a released memoryview | orjson 3.13.0 | **Not published**. Project assessment: needs a caller passing released memoryviews; none in this application | None observed | None | As above | Low | As above |
| PYSEC-2026-4403 (CVE-2026-111182, GHSA-8w9h-qcf8-jg86): key hash collision assigns values to the wrong field in `loads()` | orjson 3.13.0 | **Not published**. Project assessment: authorisation bypass where orjson parses untrusted JSON; Flask request parsing here uses the standard `json` module | None observed | None | As above | Low | As above |
| PYSEC-2026-4406 (CVE-2026-120506, GHSA-x24x-6cph-g679): heap overflow in `dumps()` of nested arrays | orjson 3.13.0 | **Not published**. OSV lists an upstream fixing commit (506b3fa) but no released version | None observed | Fix committed upstream, **not released** | As above | Low | As above |

**What remains.** Eight advisories remain **unresolved**: none is fixed, none is described here as fixed. The decision
not to block R1 rests on the embedded configuration and on the evidence above. It is the project's own assessment
and needs the security reviewer's sign-off (S13-10). An independent penetration test has **not** been carried out.
Re-run `pip-audit` before any release and upgrade as soon as fixed releases appear.

## Phase 18 reassessment (2026-12-17)

Phase 18 changed the ingestion pipeline: PDF documents from ICMR and NHM, 27 more PMC articles and 24 NCI PDQ pages.
The previous mitigations were therefore re-checked, not assumed.

* **What reaches Chroma is unchanged.** It receives chunk ids, server-computed embeddings and metadata from the
  administrator-run corpus import (`ChromaVectorStore.upsert`). Document text and PDF content are stored in the
  database, not in Chroma. Questions are never sent to Chroma.
* **orjson is not called.** Measured on 2026-12-17: an instrumented run of ingest + index + search in embedded
  (`chroma-persistent`) mode made **0** calls to `orjson.dumps` or `orjson.loads`. In the installed chromadb 1.5.9,
  orjson is referenced only by the HTTP client and server modules (`chromadb/api/fastapi.py`,
  `async_fastapi.py`, `base_http_client.py`, `server/fastapi`). Production refuses `chroma-http`.
* **The new attack surface is the PDF parser (PyMuPDF).**
  * Only allow-listed publisher hosts are fetched (`ALLOWED_HOSTS`).
  * Size is capped at 16 MB and length at 400 pages.
  * Encrypted and corrupt files are refused.
  * Only text spans are read: links, annotations, attachments, scripts and metadata are ignored.
  * Parsing runs in the administrator's acquisition step, never on user uploads.
  * Tests: `tests/knowledge/test_phase18_lifecycle.py::test_pdf_*`.
* **Remaining risk is unchanged:** low, not zero. Security reviewer sign-off is still required.

## Re-check on 2026-12-23 (Phase 24)

`pip-audit` on the new lock file lists 14 entries, which are 9 different advisories in 3 packages. **None has a fixed release**;
chromadb 1.5.9 and orjson 3.13.0 are still the newest versions. `npm audit`: 0.

* **New: Pillow 13.0.0, CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9).** A crafted TIFF can crash ImageMath. PreventVital never calls
  ImageMath, and only the PNG, JPEG and HEIF decoders can open an upload (`labs/files.PILLOW_FORMATS`,
  `tests/security/test_controls.py`).
* **Changed:** CI now fails for an advisory that is not in `governance/security/accepted_advisories.json`, for a listed one that has
  received a fix, and after the review date (2027-03-31). Production and CI install exactly `requirements.lock`, with hashes.
* **Unchanged:** the interim acceptance is by engineering. An independent security reviewer has not confirmed it, so W08 stays open.
