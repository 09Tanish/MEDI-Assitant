# Dependency advisories: chromadb and orjson (Phase 10, §21)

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
* The pip-audit step reports but does not fail CI. This is deliberate while no fix exists; otherwise every build
  would be red with no action available.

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
