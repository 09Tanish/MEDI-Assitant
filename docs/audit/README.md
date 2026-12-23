# System audit workspace

**Subject:** commit `f43e736297c86193b809a980a4995d3237037f26` (PR #27), frozen. **Authorization:**
`governance/system_audit_authorization_2026-12-23.json`. The audit reports only: no feature change, merge, deployment or activation.

**Independence:** the auditor is the same developer agent that built the system. This is a self-audit. It does not replace the
independent reviews in W08, W10 and W25.

## Files

| File | Content |
|---|---|
| `findings.json` | The one register of findings. Edit only here |
| `FINDINGS.md` | Generated: `python docs/audit/build.py`; `--check` also verifies files, weakness and hazard references |
| `AUD-NN_<area>.md` | One short report per audit |

## Rules for findings

* ID `AUD-<audit>-<number>`, never reused. **Verified** means seen in code, a test, a stored result or a run. Everything else is a
  **hypothesis** and says what would settle it.
* A problem already in the weakness, hazard or limitation records is not a new finding. The report refers to its existing ID.
* Severity: **critical** = harm, data exposure or data loss possible in a reachable function now; **high** = a safety, privacy or
  integrity control fails in a realistic case; **medium** = quality or assurance clearly reduced; **low** = minor; **info** = strength.
* Effort: S up to 1 day, M up to 1 week, L up to 1 month, XL longer or needs outside people. These are rough judgements for a
  human developer.
* Closing an audit finding never closes a weakness or a hazard.

## Audit queue

| Audit | Area | State |
|---|---|---|
| AUD-00 | Baseline and record integrity | **Done**: [report](AUD-00_BASELINE.md) |
| AUD-01 onwards | Set by the owner's audit tasks. The 14 areas in `docs/quality/SYSTEM_AUDIT_READINESS.md` are the default | Waiting for the first task |
