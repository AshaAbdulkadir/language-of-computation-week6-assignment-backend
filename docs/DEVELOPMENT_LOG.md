# Development Log

**Project:** Module 6 library backend (MSAI-5523)
**Owner:** Asha Abdulkadir. AI-assisted with Claude Code, directed and reviewed by Asha at an approval gate after each step.

## 2026-12-05: Discovery and baseline (Steps 1 and 1B)

**Discovery (read-only).**
- Inspected the Module 2 schema and the Module 4 rules, engine, and tests.
- Inspected George's frontend repository, read-only.
- Checked the local tools.
- Confirmed the local `books.csv` is byte-identical to the upstream goodbooks-10k file (SHA-256 `4d21d0e0...acb76a`).

**Baseline.**
- The Module 4 suite was run in an isolated Python 3.9.6 virtual environment with pytest 8.4.2: 59 collected, 59 passed, matching the recorded baseline name for name.
- The three-run ingestion sequence, run on a disposable copy, reproduced the recorded counts.
- It also reproduced a `books.db` byte-identical to the Module 4 one (SHA-256 `ba9b0a4d...`).
- Docker Desktop was started and verified, and port 8000, 5432, and 5173 were free.

**Findings recorded then.**
- George's repository had no open pull request, although the brief mentioned one.
- His recorded test counts (209 passed on the development server, 197 on the production build) differ from the 193 mentioned in the brief.
- His collaborator invitation had gone to a different GitHub account than `AshaAbdulkadir`.

## 2026-12-05 to 2026-12-06: Design (Step 2)

- Proposed the architecture, schema, API contract, business rules, Docker design, and test plan.
- Approved with decisions A1 to A12 and safeguards S1 to S10 (see `ARCHITECTURE_DECISIONS.md`).

## 2026-12-06: Foundation (Step 3)

**Done**
1. **Preflight.** Verified the GitHub login (`AshaAbdulkadir`) and confirmed that the repository and folder did not exist yet.
2. **Compatibility.** Confirmed that `python:3.13-slim` and `postgres:17` publish both arm64 and amd64 images. Resolved and pinned dependencies inside `python:3.13-slim`, and confirmed amd64 wheels for the two compiled packages.
3. **Repository.** Created the public repository with an initial README on `main` (`9daca5b`), then created `feature/foundation`.
4. **Module 4 files.** Copied nine files from commit `57ff921` with `git show`, compared each with both the commit and the working tree, and recorded the SHA-256 hashes. The dataset license was checked: CC BY-SA 4.0, now attributed.
5. **Application.** Wrote the schema, the idempotent initializer, staging loader, reconciliation and export tools, the seed data, the health endpoint, the error handlers, CORS, the Dockerfile, and the Compose file.
6. **Verification.**
   - Built the image and started the stack.
   - Ran the Module 4 suite unchanged in the container and on the host.
   - Ran 72 Module 6 tests.
   - Reconciled the operational database, proved the checks can fail, and checked restart persistence.
   - All results are in `TEST_RESULTS.md`.

**Challenges and how they were resolved**

| Challenge | Resolution |
|---|---|
| Module 4 keeps its database and log paths in module variables that `main()` reads at run time | The loader points them at a temporary folder, the same mechanism the Module 4 tests use. No line of `ingest.py` changed. |
| `jsonb` would reorder the keys of the stored Module 4 log record | Used `json`, which keeps the text. A test proves the export writes exactly what Module 4's own log writer writes. |
| The Module 4 engine timestamps its log in the process's local time zone, which is UTC in a container | Set `TZ` from `APP_TIMEZONE`. The stored run time reads `-0600 CST`. |
| Module 4 tests import `from conftest import ...` | They run in their own pytest invocation from `module4/`, exactly as the Module 4 README says. |
| Seed loans begin up to 40 days before first start, but the planned synthetic copies were dated "today" | Synthetic copies have an unknown (NULL) acquisition date. |
| `module4/books-batch2.csv` has CRLF line endings (32 carriage returns); the repository rule `* text=auto eol=lf` would have rewritten it on commit, breaking its SHA-256 and the Module 4 inputs on every fresh clone | Found by counting carriage returns in every copied file before the first commit. Added `module4/** -text` to `.gitattributes`, and verified with `git check-attr` and a fresh clone. |
| Tests must never touch the operational database | Name guard, explicit test URLs, and a before-and-after fingerprint of the operational database (S4). |

**AI mistakes and corrections** (recorded as they happened)

| # | Mistake | Effect | Correction |
|---|---|---|---|
| 1 | Step 1B: piped `docker run hello-world` into `head`, which closed the pipe during the image download | The first hello-world check did not complete | Reran without the pipe; it passed |
| 2 | Step 1B: a `grep` for `linux/arm64` excluded the real platform name `linux/arm64/v8` | Briefly reported the Python and PostgreSQL images as amd64-only | Fixed the pattern; both architectures confirmed |
| 3 | Step 2 design: the ISBN-13 CHECK was written with a wrong repeat count (`{12}`) and stray drafting text was left in the proposal | The proposal contained an invalid constraint | Implemented the correct `'^97[89][0-9]{10}$'` with the `9790` exclusion; tested |
| 4 | Step 2 design: synthetic copies defaulted to today's date | Would have contradicted the seeded loan history | Changed to NULL (see challenges) |
| 5 | Step 2 design: proposed `jsonb` for the ingestion log | Key order lost | Changed to `json` |
| 6 | Step 3: ran `pytest -c module4/pytest.ini` from `/app`. The Module 4 `testpaths = tests` was resolved against the working directory, so 131 tests (both suites) ran together. The comparison script then matched no lines because of the different path prefix. | A first T01 result that was not a valid regression run | Reran from `module4/` as its README specifies: 59 collected, identical to the baseline. Only the second run is recorded as T01. |
| 7 | Step 3: a timing helper reused the variable holding the start time | Printed "5 s" for a full `down` and `up` | Recorded the correct figure (about 12 s; the API was healthy 5 s after `up -d` returned) |

**Open items at the end of Step 3**

- **Commit identity.** The global Git configuration on this computer commits as `Asha Abdulkadir <169194853+aabdulkadir2024@users.noreply.github.com>`. Weeks 3 and 4 were committed the same way. GitHub therefore credits these commits to the `aabdulkadir2024` account, not `AshaAbdulkadir`, even though `AshaAbdulkadir` owns the repository. (Resolved in Step 3B.)
- The foundation branch waited for review (D1).

## 2026-12-06: Foundation review and merge (Step 3B)

**Commit identity.** Three separate things are involved:
- **Repository ownership:** which GitHub account the repository belongs to (`AshaAbdulkadir`).
- **Authentication:** which account the `gh` and `git push` credentials log in as (`AshaAbdulkadir`).
- **Commit attribution:** the name and email written inside each commit. GitHub links a commit to whichever account owns that email.

Ownership and authentication were already `AshaAbdulkadir`, but commits carried the email of the other account. In Step 3B:
- **This repository only** now uses `Asha Abdulkadir <108083155+AshaAbdulkadir@users.noreply.github.com>`. That is GitHub's ID-based noreply address for `AshaAbdulkadir` (account ID 108083155), set with `git config --local`.
- The global configuration and the earlier course repositories were not changed.
- The six foundation commits (`f4e6ac1` to `aa63559`) keep their original attribution. They were not rewritten or force-pushed.
- The account's list of verified emails could not be read: the GitHub CLI token lacks the `user` scope, and the scope was not widened. Attribution was instead confirmed on GitHub after the first commit made with the new identity.

**Review of pull request #1.**
- **Files:** 56, all foundation files. No `.env`, database files, caches, or unrelated coursework.
- **Credential and personal-data scan of every added line:** no tokens or keys. The only email addresses are fictional `example.edu` ones and noreply addresses.
- **One accepted item:** the unchanged `module4/test-results.txt` contains a local macOS path that shows the username. It is kept because the identical file is already public in the Module 4 repository, and editing it would break its recorded SHA-256.
- **Dataset and authorship:** the dataset license (CC BY-SA 4.0) and authorship are documented in the README and `module4/PROVENANCE.md`.
- **Corrections:** the README status table was updated for the merge, and this log's open items were closed. These changes are documentation only, so the test suites were not rerun.

**Merge.** Approved by Asha. Pull request #1 is merged into `main` with a merge commit; the merge commit is in the Git history. The `feature/foundation` branch is kept.

**Open items**
- Not yet done: the books, members, loans, and dashboard endpoints; the collaborator invitation; the handoff to George.

## 2026-12-06: API and business logic (Step 4)

**Done**
- **Shared infrastructure:**
  - business rule constants (`app/rules.py`)
  - dictionary rows, read snapshots, and write transactions (`app/db.py`)
  - database failures mapped to 503 on every endpoint
  - the error helpers, and request models that forbid unknown fields
  - search, sorting, and paging helpers, and a replaceable "today"
- **Endpoints:** books (5), members (5), loans (4), the dashboard, and the optional ingestion runs endpoint, alongside health.
- **Tests:** 90 new: API, concurrency, dashboard reconciliation, error format, CORS, OpenAPI, and unit tests. Write tests use a fresh copy of a template database each time.
- **Verification:**
  - Ran both suites: 162 and 59 passed.
  - Injected three faults to confirm the tests catch them.
  - Collected real HTTP evidence in a disposable Compose project.
  - Recreated the operational API on the new image, using read-only checks only.
- **Commits:** six implementation commits plus documentation, all as `Asha Abdulkadir <108083155+AshaAbdulkadir@users.noreply.github.com>`.

**Decisions made while implementing** (also in `ARCHITECTURE_DECISIONS.md`)
- **S2 for lent manual books:** title, authors, and ISBN lock once a book has loan history, while publication year stays editable. This adds the code `book_identity_locked`.
- **Identifier limits:** IDs above 2147483647 are rejected with 422. Without that, they would overflow PostgreSQL `integer` and return 500.
- **Dashboard shape:** the dashboard's `loans` uses the same shape as the loan list's `counts`, so it gains `all`.
- **Search length:** `q` is limited to 200 characters instead of 10 words.
- All of these are listed with their frontend impact in `API_CONTRACT.md`.

**AI mistakes and corrections**

| # | Mistake | Effect | Correction |
|---|---|---|---|
| 8 | Wrote `count(*) AS all`. `all` is a reserved word in PostgreSQL. | Would have failed every loan list request | Caught on review before the first run; quoted as `"all"` |
| 9 | Declared each path parameter as one shared `Path(...)` object reused by several endpoints | Risk of FastAPI sharing state between endpoints | Changed to `Annotated[int, Path(...)]` before the first run |
| 10 | Named a test fixture `sql`, which shadowed `from psycopg import sql` in the same `conftest.py` | First run: 1 error at setup (`'FixtureFunctionDefinition' object has no attribute 'SQL'`) | Imported the module as `pgsql` |
| 11 | Picked `4390234830` as an "invalid ISBN" without checking that its check digit was actually wrong | The test could have been wrong | Replaced, before running, with the 9-digit `043902348`, which is certainly invalid and also proves manual entry is not padded (A7) |
| 12 | Left a meaningless alias assignment in a dashboard test helper | Untidy code | Removed |
| 13 | Counted 161 tests from the recorded `-s` output, because the recovery test's printed line split its result line | Possible miscount in the report | Rechecked: pytest collected and passed 162 |
| 14 | The randomized 12-request race alone did not detect a missing member lock (fault M1) | A race test alone would have given false confidence | Kept the deterministic lock test that does detect it, and recorded this in `TEST_RESULTS.md` |

**Observed limitations**
- **CORS rejection format.** A CORS preflight from an origin that isn't allowed gets Starlette's plain-text 400, not the JSON error body.
- **Accents.** Search does not fold accents.
- **Single worker.** Uvicorn runs one worker, which is enough for local use.
- **Demo data drifts.** Statuses move as days pass, because the demonstration loans are dated relative to first start (A9). For the 2026-12-10 presentation, statuses will have moved four days. Any fresh demonstration database must be prepared in a disposable project, never by resetting the operational one (S1).
- **Deprecation warning.** The `httpx2` warning from the test client is still present.

**Open items**
- Review and merge of the `feature/api` pull request (D1).
- Not yet done: the collaborator invitation, the handoff to George, a real-browser CORS check, and the Windows check.

## 2026-12-06: Final validation and merge (Step 5)

**Done**
- **OpenAPI fix:** every operation now documents 500 and 503. Two tests now hold the documentation to behavior: for every operation, each documented 404, 409, and 422 response is triggered by a real request, and 500 and 503 are triggered for all 17 operations.
- **Documented exceptions and limitations:**
  - the plain-text 400 for a rejected CORS preflight, documented as the one exception to the JSON error format
  - accent-sensitive search
  - the test client deprecation warning, which needs no dependency change
- **End-to-end validation** in a disposable project from a fresh clone:
  - an uncached build
  - initial data, the full API, Swagger
  - the original `report.html` with an exported log in a real browser
  - real-browser CORS from an approved and an unapproved origin
  - persistence, database outage and recovery, and a destructive reset confined to the disposable volume
- **Documentation:**
  - Saved `docs/openapi.json` from the running API.
  - Wrote `docs/FRONTEND_INTEGRATION.md` for George.
  - Rewrote the README for macOS and Windows users.
  - Brought the contract, rules, decisions, provenance, and test results up to date.
- **George's repository:** checked again, read-only. It was unchanged since 2026-12-05 and had no open pull requests, so his questions are as recorded.

**AI mistakes and corrections**

| # | Mistake | Effect | Correction |
|---|---|---|---|
| 15 | The Step 4 report said every 4xx and 5xx response was documented, but the OpenAPI summary listed no 500 responses | An overstated claim in the report; found by Asha's review | Added 500 to every operation, and added tests that compare documented errors with actual responses for all 17 operations |
| 16 | The first draft of `FRONTEND_INTEGRATION.md` promised George that any later change "will not remove or rename existing fields", a commitment made on Asha's behalf | Would have committed Asha to a policy she had not approved | Reworded before commit: no further changes are planned, and Asha will tell George before any change is merged |

**Verified observation:** an uncached build's log showed one `CACHED` step. It was checked rather than assumed: the step is `WORKDIR /app`, and every Python package was downloaded again.

**Open items after this step**
- Windows confirmation (George).
- The collaborator invitation to `AshaAbdulkadir` (George sends it) and Asha's invitation of `Georgec4444` to the backend.
- Sending the handoff, and the Canvas submission.
- Optionally, preparing a fresh demonstration database for the 2026-12-10 presentation, in a disposable project (S1).
