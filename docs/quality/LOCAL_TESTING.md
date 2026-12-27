# Test on your own machine

| Command | |
| --- | --- |
| `make ci-local` | **Level 1**, before every commit. The quick checks |
| `make ci-full` | **Level 2**, before a merge. Everything that one machine can do |
| `make setup`, `lint`, `test-unit`, `test-integration`, `test-e2e`, `test-security`, `build` | One group, where this project has it |
| `make clean` | Removes `.ci-local/` and what the program started |

**Level 3** is GitHub, and only when the owner allows it. On Windows write `.\make.ps1` instead of `make`. Both call `python ci/local.py`, which needs Python 3.11 or newer.
You also need: Python 3.12, Node.js 22, Docker, Tesseract with English, and the programs of PostgreSQL 16 (`pg_dump`).

| Exit code | Meaning |
| --- | --- |
| 0 | Everything ran and passed |
| 1 | Something failed |
| 2 | Nothing failed, but a test was skipped or a step could not run. **That is not "tested"** |

`.ci-local/report.md` names the exact commit, uncommitted changes, and the passed and skipped tests of every step.
Each step gets its own new database with a random password or none, reachable from this machine only. Steps do not see your keys or addresses.

## What runs
| Step | Group | Level |
| --- | --- | --- |
| Tests of the local runner | `test-unit` | 1 and 2 |
| Style | `lint` | 1 and 2 |
| Types | `typecheck` | 1 and 2 |
| Frontend | `test-unit` | 1 and 2 |
| Clinical assurance checks | `test-unit` | 1 and 2 |
| Emergency evaluations | `test-integration` | 2 |
| Tests with SQLite and PostgreSQL (3 parts) | `test-integration` | 2 |
| Known vulnerabilities and static analysis | `test-security` | 2 |
| The committed frontend is what the source builds | `build` | 2 |
| Clean installation as in README.md | `test-e2e` | 2 |

## Not covered here
- `container`, `windows-demo`: the release image with its journeys, and the demonstration on Windows.
- `rag-eval`, `ncd-embeddings`, `ncd-eval`: real embedding models with PyTorch, about 40 minutes of work on five machines.
- `scheduled-checks.yml` runs only from the default branch, where it does not exist yet. So the weekly check for retracted sources has never run.

## On GitHub
The repository is public, so its runs cost no minutes of the account. In December they would have been 12,754 minutes (measured, each job rounded up), the most of all projects. Every commit started all jobs twice: for the push and for the pull request. With one run for each commit the same month would have been 5,955 minutes (replayed), 53% less. No job was removed. **Not yet run on GitHub.**

**Still needs a check there:** One run of the changed workflow for a pull request, with all jobs. The other stacked branches keep the old triggers until this change reaches them.

## Results of 27 December 2026
On a Linux machine, commit `08f45b8` with the wider static analysis added. **`make ci-full` ended with 1:** the emergency model comes from huggingface.co, which that machine could not reach. Everything else passed.

| Check | Result |
| --- | --- |
| Style, types, static analysis, known vulnerabilities, committed frontend | Passed |
| Frontend tests | 112 passed |
| Clinical assurance checks | Passed |
| Tests with SQLite and PostgreSQL 16, three parts | 3,248 passed, 5 skipped: one needs the emergency model, three need PaddleOCR or docTR, one a real embedding model |
| Emergency evaluations `independent_v1` and `independent_v2`, and the check of claims | Ran without an error, without the emergency model |
| **Emergency evaluation of the release (`holdout_v3`)** | **Not run: the model was missing. The tool refuses to give figures without it, as it should** |
| **Clean installation as in README.md** | **Not checked: it stops where it downloads the model** |

The last two decide about safety. Run `make ci-full` on a machine that reaches huggingface.co before anything is released.
