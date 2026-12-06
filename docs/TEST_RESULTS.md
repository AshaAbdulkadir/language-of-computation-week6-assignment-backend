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
