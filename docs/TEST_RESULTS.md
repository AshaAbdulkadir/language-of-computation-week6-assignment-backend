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
