# Test Results

Only results that were actually run are recorded here. Raw output is in `docs/test-results/`.

## Run of 2026-12-06 (foundation, branch `feature/foundation`)

### Environment

| Item | Value |
|---|---|
| Host | macOS on Apple silicon (arm64), Docker Desktop 4.90.0, Engine 29.7.2, Compose v5.5.1 |
| API image base | `python:3.13-slim`, digest `sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`, Python 3.13.18 |
| Database image | `postgres:17`, digest `sha256:97fb53376be3e4fb1a8a61421daa69dcc3bf2fa39bda3259f5245f9a455af1a9`, PostgreSQL 17.12 |
| Test tools | pytest 8.4.2, pluggy 1.6.0 |
| Dependency check | `pip check`: "No broken requirements found." amd64 wheels for `psycopg-binary` 3.3.9 and `pydantic-core` 2.50.5 (Python 3.13) confirmed with `pip download --platform manylinux2014_x86_64`. |

### Automated tests

| Suite | Command | Collected | Passed | Failed | Skipped | Errors | Time |
|---|---|---|---|---|---|---|---|
| T01 Module 4 regression, unchanged, in the container (Python 3.13.18) | `docker compose run --rm -w /app/module4 api python -m pytest -v` | 59 | 59 | 0 | 0 | 0 | 6.19 s |
| T01 Module 4 regression on the copied files, host (Python 3.9.6) | `python -m pytest -q` in `module4/` with the Step 1B virtual environment | 59 | 59 | 0 | 0 | 0 | 8.43 s |
| Module 6 foundation tests | `docker compose run --rm api python -m pytest -v -rA` | 72 | 72 | 0 | 0 | 0 | 7.31 s |

**T01 comparison with the recorded baseline** (`module4/test-results.txt`, Python 3.9.6): all 59 test names and outcomes are identical (`diff` of the sorted results produced no output). No test, rule, source file, or expected result was changed.

**Warning (1):** `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` It comes from the test client library. It is not a test failure.

**Module 6 tests by file**

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_units.py` | 24 | Publication year derivation, test database safety guard, error body, settings, seed plan rules |
| `tests/regression/test_module4_provenance.py` | 3 | T02: copied files match their SHA-256 records; no unrecorded files; `books.csv` is the original |
| `tests/integration/test_initialization.py` | 9 | T03, T05, seed coverage, initialization markers |
| `tests/integration/test_reconciliation.py` | 3 | T04, preservation of negative years, unknown years, and empty raw ISBNs |
| `tests/integration/test_idempotency.py` | 3 | T06, T07, T08 |
| `tests/integration/test_constraints.py` | 23 | T09: 20 invalid records rejected, plus 3 checks of what must still succeed |
| `tests/integration/test_api_foundation.py` | 7 | Health 200 and both 503 cases, OpenAPI, `/docs`, 404 format, CORS allowed and refused |

### Operational stack (the database the application uses)

**Build and start**

| Step | Measured |
|---|---|
| `docker compose build` (base image already downloaded) | 9 s |
| First `docker compose up -d` to API `healthy` (new volume) | 17 s |
| Initialization itself (staging ingest, copy to PostgreSQL, copies, seed) | 0.93 s (log timestamps 06:31:00.358 to 06:31:01.287 UTC) |
| `docker compose restart api` to `healthy` | 5 s |
| `docker compose down` then `up -d`, volume kept | about 12 s in total (API healthy 5 s after `up -d` returned) |

**Service status**

```
week6-library-api-1   Up (healthy)   127.0.0.1:8000->8000/tcp
week6-library-db-1    Up (healthy)   5432/tcp        (not published to the host)
```

The API process runs as `uid=10001(appuser)`. `docker port week6-library-db-1` lists nothing, and nothing listens on host port 5432.

**Table counts** (read-only query)

| Table | Rows |
|---|---|
| books | 10,000 (all `source = 'csv'`, book_id 1 to 10000) |
| book_copies | 10,000 (all synthetic) |
| members | 6 |
| loans | 10 (8 unreturned) |
| ingestion_runs | 1 (`books.csv`, completed: read 10,000, loaded 10,000, updated 0, skipped 0, rejected 0, warnings 763, review 11) |
| app_meta | 4 (`schema_version=1`, `seed_version=1`, `seed_date=2026-12-06`, `initialized_at=2026-12-06T06:31:01+00:00`) |

**Reconciliation** (`python -m app.ingestion.reconcile`, read-only, against the operational database)

```
staging_rows 10000, postgres_csv_rows 10000, missing 0, extra 0
columns_compared 28, fields_compared 280000, mismatch_count 0
negative_publication_years 31, unknown_publication_years 21, unknown_year_with_raw_text 0
empty_raw_isbn 700, empty_raw_isbn13 585, null_raw_isbn 0, null_raw_isbn13 0
```

**Proof that the checks can fail.** In a disposable database `library_mutation_test` (initialized, then dropped):
- Before any change, reconciliation reported 0 mismatches.
- After two deliberate changes, it reported exactly 2 mismatches. One was `ratings_count` on book 42. The other was book 106's empty raw `isbn` changed to NULL, which confirms that `''` is never treated as NULL.
- With the partial unique index `loans_one_open_loan_per_copy` dropped, a second open loan on the same copy was accepted (2 open loans), which confirms that the index is what blocks it.

**Persistence and idempotency**

- The operational fingerprint is row counts, the newest timestamps, and the `app_meta` markers. It was identical:
  - before and after `docker compose restart api`
  - before and after `docker compose down` followed by `docker compose up -d` (the volume `week6-library_pgdata` was kept)
- Both restarts logged: `Database already initialized at 2026-12-06T06:31:01+00:00; no data was changed.`

**Health and OpenAPI** (requested from the host)

```
GET /api/health      200  {"status":"ok","database":"ok","initialized":true,"books":10000,"as_of":"2026-12-06"}
GET /openapi.json    200  OpenAPI 3.1.0, title "Library API", paths: ["/api/health"]
GET /docs            200  text/html
GET /api/nope        404  {"error":{"code":"not_found","message":"No resource exists at this address.","details":[]}}
```

**Ingestion log export.** `export_log` wrote 6,296,164 bytes, copied out with `docker compose cp`. It contains 1 run with the 11 Module 4 keys in their original order, `counts` showing 763 warnings and 11 to review, 741 attention records (11 flagged for review), and 15,849 repairs. The run time is recorded as `2026-12-06 00:31:00 -0600 CST`.

**Test isolation.**
- After the test session, the only `library%` database on the server was `library`, because the test databases had been dropped.
- The operational fingerprint fixture compared real values (it was not reporting "unavailable"), and the session passed.

### Fresh clone in an isolated Compose project

To prove the pushed branch works from GitHub alone, without touching the operational stack (S1):
- Cloned `feature/foundation` (`b760545`) into a temporary folder. `shasum -a 256 -c module4/SHA256SUMS` reported OK for all 9 files. This includes `books-batch2.csv`, whose CRLF line endings `.gitattributes` preserves. The clone was identical to the local working tree.
- Started it as the separate project `week6-library-freshclone` on `127.0.0.1:8001`, with its own volume `week6-library-freshclone_pgdata`. Healthy 11 s after `up --build`, with `books: 10000`.
- In that project: Module 6 tests 72 passed (7.36 s); Module 4 suite 59 passed (6.16 s).
- **Destructive reset (T19, disposable project only):**
  - `docker compose -p week6-library-freshclone down -v` removed only `week6-library-freshclone_pgdata`. `week6-library_pgdata` remained.
  - The next `up` re-initialized from scratch (10,000 books, 10,000 copies) and was healthy in 11 s.
- The operational fingerprint was identical before and after all of the above.
- The disposable project, its volume, and its image were then removed.

### Not yet verified

- Opening the exported log in `module4/report.html`: this needs a person to choose the file in a browser.
- The Windows instructions, on a Windows computer (George).
- CORS from a real browser on `http://localhost:5173`. Only the test client checked it.
- A first start on a computer that has never downloaded the images. All timings above had the base images cached.

## Run of 2026-12-06 (API, branch `feature/api`, Step 4)

### Automated tests

| Suite | Command | Collected | Passed | Failed | Skipped | Errors | Time |
|---|---|---|---|---|---|---|---|
| Module 6 tests (foundation and API) | `docker compose run --rm api python -m pytest -v -rA -s` | 162 | 162 | 0 | 0 | 0 | 27.59 s |
| T01 Module 4 regression, unchanged | `docker compose run --rm -w /app/module4 api python -m pytest -v` | 59 | 59 | 0 | 0 | 0 | 6.13 s |

**Total: 221 passing (131 before this step).** The 59 Module 4 names and outcomes are again identical to `module4/test-results.txt`. Raw output: `test-results/2026-12-06-step4-module6-tests.txt` and `test-results/2026-12-06-step4-T01-module4-regression.txt`. One warning, unchanged from Step 3: Starlette recommends `httpx2` for the test client.

**New tests (90)**

| File | Tests | Covers |
|---|---|---|
| `tests/api/test_books_api.py` | 29 | T11, T17, B4, B5: paging, deterministic sorting (BCE first, unknown years last both ways), search across fields, ISBNs with hyphens or spaces, years, literal wildcards, availability filter, detail with raw fields, manual create with one copy, 979 ISBNs, invalid ISBNs and years, missing, blank, extra, and mistyped fields, duplicate ISBNs, imported book protection, edits before and after lending, deletion |
| `tests/api/test_members_api.py` | 8 | T12: listing with computed counts, search, filters, sorting, registration, case-insensitive email uniqueness, validation, edits, removal rules |
| `tests/api/test_loans_api.py` | 16 | T13, T14, T16, B6, B8: counts for every status, counts independent of status and page but following search, boundaries (due yesterday, today, today + 3, today + 4; the date moving forward), checkout dates and inventory, no client dates, suspended member, 5-loan limit including overdue, no copy, duplicate borrowing, return, duplicate return, suspended member returning |
| `tests/api/test_concurrency.py` | 4 | T15: 20 members race for one copy (exactly 1 succeeds); one member races for 12 books (exactly 5 succeed); a copy locked by another transaction is skipped without waiting; a held member lock makes a checkout wait and then correctly refuse at the limit |
| `tests/api/test_dashboard_api.py` | 5 | T16: dashboard equals statistics recomputed in Python from raw rows; equals the list endpoints' counts; follows checkout, return, and the date; ingestion runs endpoint |
| `tests/api/test_errors_cors_openapi.py` | 7 | T24, T22, T20: error body for 404, 405, 409, 422 (including malformed JSON), and 500 without internals; 503 on five endpoints while the database is missing, then recovery; CORS preflight allowed and refused; OpenAPI lists exactly the 17 operations, documents every error with `ErrorResponse`, and has no client dates in `LoanCreate` |
| `tests/unit/test_query_and_isbn.py` | 21 | Wildcard escaping, ISBN detection, parameter binding, paging arithmetic, manual ISBN validation |

**Recovery (T22).** With the database missing, the health, books, dashboard, loans, and member-create endpoints each returned 503 `database_unavailable`. After the database was created, the API answered 200 within 0.1 s, with the same running application and no restart.

### Proof that the tests detect faults

Each fault was injected, the image rebuilt, the relevant tests run, and the file restored with `git checkout`:

| Injected fault | Result |
|---|---|
| M1: checkout no longer locks the member row | `test_member_lock_serializes_checkouts_for_the_limit` failed. The randomized 12-request race still passed, so the deterministic test is the one that guards this rule. |
| M2: due-soon boundary changed from `<=` to `<` | 7 tests failed (status counts, boundaries, dashboard reconciliation) |
| M3: search no longer escapes `%` and `_` | 2 tests failed (literal wildcard search and its unit test) |

### Evidence from real HTTP requests

A disposable Compose project (`week6-library-demo`, port 8001, its own volume) was started from the same code, exercised over HTTP, then removed with its volume and image. Full transcript: `test-results/2026-12-06-step4-api-evidence.txt`.

**Checkout and return inventory (book 500, member 6)**

| Moment | Book 500 available | Member 6 active loans | Dashboard available copies | Dashboard loans (all, active, on_loan, returned) |
|---|---|---|---|---|
| Before | 1 | 0 | 9,993 | 10, 8, 4, 2 |
| After checkout (201, due today + 14) | 0 | 1 | 9,992 | 11, 9, 5, 2 |
| After return (200) | 1 | 0 | 9,993 | 11, 8, 4, 3 |
| Second return | 409 `loan_already_returned` | | | |

(The dashboard showed 9,993 rather than 9,992 at the start because a manual book with one copy had been added earlier in the same run.)

**Concurrency over real HTTP** (separate Uvicorn server, parallel clients):
- 20 members requesting book 700 (one copy) at once: `{201: 1, no_copy_available: 19}`.
- One member requesting 12 different books at once: `{201: 5, loan_limit_reached: 7}`. Afterward the member had 5 active loans.

**Dashboard against independent SQL** (end of the same run):

| Statistic | API | Independent SQL |
|---|---|---|
| titles, copies | 10,001, 10,001 | 10,001, 10,001 |
| available copies | 9,987 | 9,987 (copies minus distinct copies with an open loan) |
| members total, active, suspended | 28, 27, 1 | 28, 27, 1 |
| loans all, returned, unreturned | 17, 3, 14 | 17, 3, 14 |
| overdue, due soon, on loan | 2, 2, 10 | 2, 2, 10 (`due_on < today`; `today..today+3`; after `today+3`) |

### Operational stack

- The API container was recreated on the new image. It logged "Database already initialized ... no data was changed."
- `/api/health` returned 200 with 10,000 books.
- The operational fingerprint after all Step 4 work is identical to Step 3's: 10,000 books, 10,000 copies, 6 members, 10 loans (8 unreturned), 1 ingestion run, and unchanged initialization markers.
- **No write request was sent to the operational API.** All write evidence came from tests or the disposable project.
- After the test runs, the only `library%` database on the server was `library`.

### OpenAPI

`/openapi.json` (OpenAPI 3.1.0, "Library API" 1.0.0) lists 17 operations on 10 paths and 24 schemas. Summary: `test-results/2026-12-06-step4-openapi-summary.txt`.

### Not yet verified

- CORS from a real browser at `http://localhost:5173` (George's integration).
- The Windows instructions.
- `report.html` with an exported log.
- A first start with no cached images.

## Run of 2026-12-06 (final validation, Step 5)

### Changes in this step and the retest

- **Code changes:** two only.
  - Every operation now documents 500 and 503 in OpenAPI.
  - Two tests were added, which check documented errors against real behavior.
- **Retest:** both suites rerun in full after the change.

| Suite | Collected | Passed | Failed | Skipped | Errors | Time |
|---|---|---|---|---|---|---|
| Module 6 tests | 164 | 164 | 0 | 0 | 0 | 41.53 s |
| T01 Module 4 regression, unchanged | 59 | 59 | 0 | 0 | 0 | 6.21 s |

- **Total: 223 passing.** The Module 4 names and outcomes are again identical to the baseline.
- The `ERROR app.errors` lines in the raw output are log messages captured from the deliberate 500 tests, not test errors.
- Raw output: `test-results/2026-12-06-step5-module6-tests.txt` and `test-results/2026-12-06-step5-T01-module4-regression.txt`.

**The new tests check the documentation against behavior in both directions:**
- For each of the 17 operations, the set of 404, 409, and 422 responses listed in `/openapi.json` must equal the set triggered by real requests.
- All 17 operations must return documented 500 `internal_error` and 503 `database_unavailable` responses, without leaking internal text.

**Deprecation warning assessment.**
- The warning: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead`.
- Starlette 1.10.0's test client tries `httpx2` first and deliberately falls back to `httpx` with this warning. `httpx` is used only by tests.
- No compatibility failure or security issue was found, so no dependency was changed. `httpx2` 2.18.0 exists on PyPI, should Starlette remove the fallback.

### End-to-end validation in a disposable project (T18 to T22)

**Setup and build**
- A fresh clone of `feature/api` at `6fd9e89` was started as Compose project `week6-library-e2e` on `127.0.0.1:8001`, with its own volume.
- Commands were the README's, plus `-p week6-library-e2e` and `API_PORT=8001`, so the operational stack was not affected.
- All 9 Module 4 files in the clone passed `shasum -c`.
- **Uncached application build:** `docker compose build --no-cache` took 9 s.
  - BuildKit output confirms every Python package was downloaded again from PyPI; only the trivial `WORKDIR` step was reused.
  - The `python:3.13-slim` and `postgres:17` base images were already on this computer. A computer without them must also download them, which was not measured.
- **First start:** `up -d` to healthy took 11 s. The log showed: initialized 10,000 books, 10,000 copies, 763 warnings, 11 review, 6 members, 10 loans.

| Check | Result |
|---|---|
| Initial data (SQL) | books 10,000 (all `csv`); copies 10,000 (all synthetic); members 6; loans 10 (8 unreturned) |
| Documentation | `/api/health` 200; `/openapi.json` 200 (10 paths, 17 operations, 24 schemas); `/docs` 200 (Swagger UI); `/redoc` 200 |
| Full API | 24 requests: 8×200, 3×201, 1×404, 9×409, 3×422, each as expected. Transcript: `test-results/2026-12-06-step5-e2e-api-evidence.txt`. |
| Checkout and return | Book 500 available 1, then 0, then 1. Member 6 active loans 0, then 1, then 0. Dashboard available copies 9,993, then 9,992, then 9,993. Returned loans 2, then 3. Second return: 409. |
| Concurrency over HTTP | 20 members for 1 copy: `{201: 1, no_copy_available: 19}`. 1 member for 12 books: `{201: 5, loan_limit_reached: 7}`. |
| **Real browser: ingestion report** | Headless Chrome 153 opened the original `module4/report.html` (byte-identical to Module 4) and loaded the exported `ingestion-log.json` through the file input. It showed "1 run, newest first", 10,000 read, 10,000 loaded, 763 warnings, 741 rows with warnings, and 15,849 repairs. |
| **Real browser: CORS** | From a page at `http://localhost:5173`: GET 200 and JSON POST 201. From `http://localhost:5199`: both "Failed to fetch". The database confirmed no record from the blocked POST, because its preflight was refused. Results: `test-results/2026-12-06-step5-browser-report-and-cors.json`. |
| Persistence (T18) | Counts were identical (10,001 books, 10,001 copies, 29 members, 17 loans, 14 unreturned, same `initialized_at`) after `restart api` (healthy in 6 s) and after `down` then `up -d` (13 s); the volume was kept |
| Database outage (T22) | `stop db`: `/api/health` 503 at once; books, dashboard, and checkout 503 `database_unavailable` after the 3 s connection wait. `start db`: health 200 within 1.3 s and books 200, with no API restart. The container's Docker health stayed "healthy" during the 35-second outage, because Docker needs 6 failed checks 10 s apart. |
| **Destructive reset (T19), disposable project only** | `down -v` removed only `week6-library-e2e_pgdata`; `week6-library_pgdata` remained. The next `up` reinitialized in 11 s to exactly 10,000 books, 10,000 copies, 6 members, and 10 loans; the browser-created member was gone. |
| Clean-up | The disposable project, its volume, and its image were removed |

### Operational stack and earlier coursework

- **Operational database:** the fingerprint after all Step 5 work is identical to Steps 3 and 4. The API container was recreated on the final image, read-only, and logged "already initialized; no data was changed".
- **Earlier coursework:** weeks 1 to 4 have the same file hashes (6, 6, 18, and 31 files) and the same commits as the snapshot taken before the Git identity change.

### Not verified

- **Windows:** not run on Windows. George must confirm the README's Windows steps.
- **First start on a brand-new computer:** the base image download was not measured.

## Windows verification by George (2026-12-06)

**Added 2026-12-06, after the Step 5 run above.** The "Not yet verified" and "Not verified" lists in the earlier sections are kept as they were written; this section records what has been verified since. All results below were run and recorded by George (`Georgec4444`) on George's own computer, in the frontend repository. They are summarized here credited to George, not re-run.

### Environment and method

| Item | Value |
|---|---|
| Computer | Windows 11 Home, 64-bit (amd64), Docker Desktop with WSL 2 |
| Docker Desktop, Engine, Compose | 4.101.0, 29.10.1, v5.8.1 |
| Backend code | `main` at `473c12f` |
| Method | The README's Windows steps, followed exactly, in PowerShell. Nothing had to be guessed. |

### Results

| Check | Result |
|---|---|
| First `docker compose up --build -d`, with no base images downloaded before | Observed on this computer and connection: returned after 30 s; `/api/health` showed `"books":10000` 32 s after the start |
| Module 6 tests, `docker compose run --rm api pytest` | 164 passed, 0 failed, 30.54 s |
| Module 4 regression, `docker compose run --rm -w /app/module4 api python -m pytest` | 59 passed, 0 failed, 5.97 s |
| Verbose rerun of both suites (raw output kept) | 164 passed (30.05 s) and 59 passed (5.96 s) |
| Test names compared with the Mac run | All 223 names identical; every test passed on both computers |
| `/docs`, `/openapi.json` | 200; the live specification is identical to `docs/openapi.json` |
| Module 4 file checksums on the Windows checkout | All 9 pass (line endings forced to LF, as designed) |
| Application data during the test runs | Dashboard counts identical before and after each suite |

**One failure, not caused by the backend.** A first attempt at the Module 4 command was typed into Git Bash instead of PowerShell. Git Bash rewrote `/app/module4` into a Windows path and Docker refused it before any test ran. Rerun in PowerShell, as the README says, it passed. The README now warns about this.

### George's original evidence (pinned to commit `5db6b06` of the frontend repository)

- Windows installation of WSL 2 and Docker Desktop: [`DEVELOPMENT_LOG.md`, lines 2461 to 2499](https://github.com/Georgec4444/language-of-computation-week6-assignment-frontend/blob/5db6b061a3e2d1efe68bac235b65a85ef0da20ee/DEVELOPMENT_LOG.md#L2461-L2499)
- The backend run on Windows, timings, and README feedback: [`DEVELOPMENT_LOG.md`, lines 2527 to 2582](https://github.com/Georgec4444/language-of-computation-week6-assignment-frontend/blob/5db6b061a3e2d1efe68bac235b65a85ef0da20ee/DEVELOPMENT_LOG.md#L2527-L2582)
- Mac and Windows comparison: [`presentation-evidence/backend-tests-mac-and-windows/README.md`](https://github.com/Georgec4444/language-of-computation-week6-assignment-frontend/blob/5db6b061a3e2d1efe68bac235b65a85ef0da20ee/presentation-evidence/backend-tests-mac-and-windows/README.md)
- Raw Windows output: [`2026-12-06-windows-module6-tests.txt`](https://github.com/Georgec4444/language-of-computation-week6-assignment-frontend/blob/5db6b061a3e2d1efe68bac235b65a85ef0da20ee/presentation-evidence/backend-tests-mac-and-windows/2026-12-06-windows-module6-tests.txt) and [`2026-12-06-windows-module4-tests.txt`](https://github.com/Georgec4444/language-of-computation-week6-assignment-frontend/blob/5db6b061a3e2d1efe68bac235b65a85ef0da20ee/presentation-evidence/backend-tests-mac-and-windows/2026-12-06-windows-module4-tests.txt)

### Current status of the earlier "not yet verified" items

| Item (from the Step 3 to 5 sections) | Status now | Evidence |
|---|---|---|
| The Windows instructions on a Windows computer | **Verified** by George | This section |
| A first start with no cached base images | **Verified** by George: healthy in 32 s in that environment (one observation, not a benchmark) | This section |
| CORS from a real browser at `http://localhost:5173` | **Verified** in Step 5, and since by George's integrated frontend (pull request #18) in real browsers on Windows and Mac | Step 5 section above; `DEVELOPMENT_LOG.md` (2026-12-06, Steps 6 to 9) |
| Opening the exported log in `module4/report.html` | **Verified** in Step 5 in headless Chrome | Step 5 section above |
