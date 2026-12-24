# System audit workspace

**Subject:** commit `f43e736297c86193b809a980a4995d3237037f26` (PR #27), frozen. **Authorization:**
`governance/system_audit_authorization_2026-12-23.json` and the owner's methodology of the same day. The audit reports only: no change
to the application, clinical settings, labels or production settings; no merge, deployment or activation.

**Independence:** the auditor is the AI agent that built the system. This is a self-audit. It is not a clinical validation, a
penetration-test certificate or a regulatory approval, and does not replace the independent reviews in W08, W10 and W25.

**Start here:** [MASTER_SYSTEM_AUDIT.md](MASTER_SYSTEM_AUDIT.md)

## Files

| File | Content |
|---|---|
| `findings.json` | The one register of findings. Edit only here |
| `FINDINGS.md` | Generated with `python docs/audit/build.py`; `--check` also verifies files, weakness and hazard references and that the master backlog holds every finding |
| `AUD-00_BASELINE.md`, `A01` to `A08` | One report per audit |
| `datasets/` | Fresh synthetic cases, frozen before their first run. **Not for tuning** |
| `scripts/`, `results/` | Experiments and their stored output |

## Rules for findings

* ID `AUD-<audit>-<number>`, never reused. A problem already in the weakness, hazard or limitation records refers to its ID there.
* Priority: **P0** critical safety, security, privacy or data-integrity defect; **P1** major gap in reliability, accuracy, security or
  release readiness; **P2** significant improvement; **P3** optional; **S** strength. These are engineering priorities, not clinical
  severity.
* Evidence: source code, experiment, existing test evidence, external research, hypothesis, or external blocker. A hypothesis is
  never presented as an established cause.
* Effort: S up to 1 day, M up to 1 week, L up to 1 month, XL longer or needs outside people. Rough judgements for one human developer.
* Closing an audit finding never closes a weakness or a hazard.

The state after the seven optimization packages is in
[FINAL_POST_OPTIMIZATION_EVALUATION.md](FINAL_POST_OPTIMIZATION_EVALUATION.md). Its defects PO-01 to PO-05 and PO-07 are corrected in
[FINAL_CORRECTIONS.md](FINAL_CORRECTIONS.md); PO-06 is in [PERFORMANCE_BACKLOG.md](PERFORMANCE_BACKLOG.md).

## Audits

| Audit | Area | Specification |
|---|---|---|
| AUD-00 | Baseline, records and triage | Owner's authorization |
| [A01](A01_ARCHITECTURE.md) | Architecture and engineering | Received |
| [A02](A02_KNOWLEDGE_AND_VITA.md) | Knowledge, retrieval and VITA | Not received, derived |
| [A03](A03_LAB_REPORTS.md) | Laboratory reports and data quality | Not received, derived |
| [A04](A04_CLINICAL_METHODS.md) | Clinical methods | Not received, derived |
| [A05](A05_PATIENT_EXPERIENCE.md) | Patient experience and accessibility | Not received, derived |
| [A06](A06_SECURITY_AND_PRIVACY.md) | Security and privacy | Not received, derived |
| [A07](A07_OPERATIONS.md) | Operations and interoperability | Not received, derived |
| [A08](A08_SAFETY_AND_RELEASE.md) | Clinical safety and release readiness | Not received, derived |
