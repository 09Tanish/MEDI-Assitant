# MEDI-Assistant: working notes

`README.md` explains both applications, `docs/quality/CHANGE_CONTROL.md` how changes are approved.

- Medical safety comes first. The rules in "Safety rules of both, enforced in code" are never weakened, and the emergency logic never waits for a language model.
- Never mark a clinical review, approval or milestone as done. Only named people can do that.
- Synthetic patient data only. Branches are stacked: change only the one you were asked to change.

## Test locally first (since 27 December 2026)
The owner has used up the GitHub minutes of the account and paused hosted checks for all projects. **Until the owner says that they may run again:**
- Start, repeat or trigger no GitHub Actions run. Before every push, read the triggers in `.github/workflows/tests.yml`. If the push would start a run, keep the
  commit here and give the owner a git bundle. Never use `[skip ci]` to get around a check.
- Do not merge, force-push, change billing or branch protection, register runners, or deploy.
- Test with `python ci/local.py ci-local` before a commit, and `ci-full` before you call work finished. Exit code 2 means that something
  was skipped: say so, and never report it as passed.
- Never remove or weaken a test to save time. How it works, and what is not covered: `docs/quality/LOCAL_TESTING.md`.
