# Architecture Decisions

**Project:** Module 6 library backend (MSAI-5523)
**Owner:** Asha Abdulkadir
**Status of this record:** 2026-12-06, final backend validation (Step 5)

Decisions D1 to D18 were approved after discovery. Decisions A1 to A12 were proposed in the Step 2 design and approved, together with ten required safeguards, recorded here as S1 to S10. (They are numbered S so they cannot be confused with the clarifications C1 to C9 in `module4/rules.md`.)

**State** says where each decision stands in the code: **Implemented** (with evidence in `TEST_RESULTS.md`) or **Policy** (a working rule, not code). As of Step 5, no decision is still planned.

## Approved decisions D1 to D18

| # | Decision | State | Where |
|---|---|---|---|
| D1 | Feature branches and pull requests merged into `main`, for Module 6 only. Earlier assignments keep their own branch policies. | Policy | `feature/foundation`; nothing merged without review |
| D2 | GitHub account `AshaAbdulkadir` | Implemented | Repository owner |
| D3 | Separate `book_copies` table; one synthetic copy per imported book | Implemented | `app/schema.sql`, `app/init_db.py` |
| D4 | Preserve Module 4 `rules.md` v1.1; load only the original 10,000-row `books.csv` | Implemented | `module4/`, `app/ingestion/loader.py` |
| D5 | 14-day loans, due soon within 3 days, at most 5 active loans per member, no late fees | Implemented | `app/rules.py`, `app/services/loans.py` |
| D6 | Controlled book and member CRUD that protects identity, referential integrity, and loan history | Implemented | `app/services/books.py`, `app/services/members.py`, `app/schema.sql` |
| D7 | Synthetic members and loans covering the loan statuses; repeatable, no duplicates | Implemented | `app/seed.py` |
| D8 | Explicit CORS for approved local frontend origins | Implemented | `app/main.py`, `docker-compose.yml` |
| D9 | Server-side pagination and search | Implemented | `app/services/query.py` |
| D10 | ISO 8601 dates | Implemented | Pydantic `date` fields |
| D11 | One documented JSON error format | Implemented | `app/errors.py` |
| D12 | Named PostgreSQL volume | Implemented | `week6-library_pgdata` |
| D13 | Automatic, repeatable, idempotent initialization | Implemented | `app/init_db.py` |
| D14 | No authentication; local use only | Implemented | API bound to `127.0.0.1`; database not published |
| D15 | Multi-architecture images, LF line endings | Implemented | `Dockerfile`, `.gitattributes`, no shell scripts |
| D16 | Database-aware health endpoint | Implemented | `app/routers/health.py` |
| D17 | Backend computes availability, statuses, and counts | Implemented; nothing is stored | `app/services/` |
| D18 | Preserve Module 4 regression coverage; add API and PostgreSQL tests | Implemented | `tests/`, `module4/tests/` |

## Design decisions A1 to A12

| # | Decision | State | Notes |
|---|---|---|---|
| A1 | Run the **unchanged** Module 4 engine in temporary SQLite staging, then copy the result into PostgreSQL | Implemented | Reuses the tested rules instead of rewriting them. PostgreSQL is the only database the API uses. |
| A2 | Imported books are locked: their identity fields cannot be edited and they cannot be deleted. Manual books are managed (see S2). | Implemented | 409 `imported_book_locked` |
| A3 | Member status is `active` or `suspended` | Implemented | CHECK constraint |
| A4 | Overdue loans count toward the 5-loan limit; no other block | Implemented | |
| A5 | A member cannot hold two copies of the same book at once | Implemented | 409 `already_borrowing_book` |
| A6 | "Today" is the date in `America/Chicago` | Implemented | `APP_TIMEZONE`; also `TZ`, so Module 4 log times are local |
| A7 | Manually entered invalid ISBNs are rejected (422), not repaired | Implemented | `app/services/isbn.py` reuses the Module 4 checksum functions |
| A8 | Manual publication year: -3000 to the current year, not 0 | Implemented (API); database allows -5000 to 2100 so imported data is never rejected | |
| A9 | Demonstration loan dates are relative to the first-start date | Implemented | `seed_date` in `app_meta` |
| A10 | No street address for members; phone optional; fictional `example.edu` people | Implemented | |
| A11 | Ingestion log stored in the database, exportable as `ingestion-log.json` | Implemented | `app/ingestion/export_log.py` |
| A12 | Python 3.13 | Implemented | `python:3.13-slim` (3.13.18) |

## Safeguards S1 to S10 (required with the Step 3 approval)

**S1. No destructive reset of the operational database.** Destructive checks use disposable databases only. Every database the tests create or drop must have a name ending in `_test` that differs from the operational database (`tests/safety.py`). Nothing in this step ran `docker compose down -v`. *Implemented.*

**S2. Historical loan accuracy for manual books.** Loans point to copies, and a loan's book title is read through the copy at display time. Changing a book's identity after it has been lent would therefore rewrite how past loans read. Permitted manual edits (to be enforced by the API step):

| Book | Editable | Locked |
|---|---|---|
| Imported (`source = 'csv'`) | nothing | all identity fields; cannot be deleted |
| Manual, never lent | title, authors, ISBN, publication year | |
| Manual, with any loan history | publication year | title, authors, ISBN; cannot be deleted |

An attempt to change a locked field returns `409 book_identity_locked` (manual) or `409 imported_book_locked` (imported). *Implemented and tested, including that the historical loan still reads with the original title.*

**S3. The health endpoint's 503 follows the error contract.** `{"error": {"code": "database_unavailable" or "database_not_initialized", "message": ..., "details": []}}`. *Implemented and tested.*

**S4. Tests cannot modify the operational database.** (1) Name guard as in S1. (2) The app under test is always built with an explicit test database URL. (3) An automatic session fixture fingerprints the operational database read-only before and after the test session (row counts, newest timestamps, and initialization markers) and fails if they differ. *Implemented and tested.*

**S5. Logical reconciliation, not file checksums.** `app/ingestion/reconcile.py` compares every staging field with the PostgreSQL field. The only normalization is explicit: integer columns compared as integers, and every text column compared exactly, so an empty string never equals NULL. *Implemented; also shown to detect deliberate changes.*

**S6. Provenance, licensing, and publication suitability.** Module 4 files were copied from commit `57ff921` with SHA-256 records (`module4/PROVENANCE.md`, `module4/SHA256SUMS`). The source repository is already public. The dataset is CC BY-SA 4.0 and is attributed in the README and the provenance file. No credentials, private files, or unrelated coursework are included. *Implemented.*

**S7. Dashboard and pagination counts are internally consistent.** Every list request runs in one read-only REPEATABLE READ transaction, so `items`, `total`, and loan `counts` describe one snapshot; the dashboard is a single statement. Tests check that dashboard counts equal the list endpoints' counts and independent SQL. *Implemented.*

**S8. Architecture decisions and development log.** This file and `docs/DEVELOPMENT_LOG.md`. *Implemented.*

**S9. No silent removal of approved functionality.** All approved CRUD is implemented, and the optional `GET /api/ingestion/runs` was implemented too. *Met.*

**S10. Keep it practical.** Two containers, one image, no ORM, no migration framework, no message queue, and no reverse proxy. *Policy.*

## Implementation choices made in this step

| Choice | Reason |
|---|---|
| `ingestion_runs.log_entry` uses the `json` type, not `jsonb` as first proposed | `json` keeps the Module 4 record's text and key order, so the export reproduces the Module 4 log format. Tested. |
| Synthetic copies have `acquired_on` NULL, not today's date as first proposed | Demonstration loans start up to 40 days before first start; dating the copies "today" would show loans of copies the library did not yet own. |
| pytest pinned to 8.4.2 and pluggy to 1.6.0, not the newest pytest 9.2.0 | The Module 4 baseline was recorded with these versions, so the regression run differs only in Python version. |
| The Module 4 suite runs as a separate pytest invocation | Its tests import from `conftest` by name; running it in the same session as the Module 6 tests would mix two configurations. |
| `TZ` set alongside `APP_TIMEZONE` | The Module 4 engine timestamps its log with the process's local time zone; without `TZ` it would record UTC. |
| No shell scripts; the container starts with `python -m app.main` | Removes the Windows line-ending failure mode entirely. |
| API port overridable with `API_PORT` (default 8000) | Allows an isolated second Compose project for destructive checks without touching the operational stack. |
| Image tags `python:3.13-slim` and `postgres:17`, digests recorded but not pinned | Keeps security patches; the digests used for the evidence are in `docs/TEST_RESULTS.md`. |

## Implementation choices made in the API step (Step 4)

| Choice | Reason |
|---|---|
| Pool rows are dictionaries (`dict_row`) | Responses are built by column name, not position |
| Each list request is one read-only REPEATABLE READ transaction | S7: counts and items describe the same snapshot |
| Checkout locks member, then copy (`FOR UPDATE SKIP LOCKED`), then inserts | Step 2 design; proven by two deterministic lock tests and two parallel races |
| "Today" is `app.state.today`, a replaceable function | Tests freeze the date to check every status boundary; production uses `APP_TIMEZONE` |
| Request bodies forbid unknown fields | B8: a client-sent `due_on` is rejected, not silently ignored |
| Database connection failures anywhere map to 503 `database_unavailable` | One error contract for every endpoint, not only health |
| Path and query IDs are limited to 2147483647 | Larger values would overflow PostgreSQL `integer` and surface as 500 errors |
| Manual ISBN validation imports the Module 4 checksum functions | One definition of a valid ISBN across ingestion and the API |
| Write tests run on a fresh copy of an initialized template database per test; read-only tests share one copy | Isolation without a 1-second initialization per test; every name ends in `_test` and passes the S1 guard |

## Decisions in the final validation step (Step 5)

| Decision | Reason |
|---|---|
| Every operation documents 500 (`internal_error`) and 503 (`database_unavailable`) in OpenAPI | The Step 4 specification omitted 500. A test now triggers every documented error response for every operation. |
| The plain-text 400 for a rejected CORS preflight is documented as the one exception to the JSON error format, not changed | It is produced by Starlette's CORS middleware before the application runs, and only for origins that are not allowed. Wrapping the middleware would add code for a case the approved frontend never meets. |
| Search stays accent-sensitive | Documented limitation; folding accents would need the `unaccent` extension and changes to every search query. |
| Keep `httpx` 0.29.0 for the test client despite Starlette's deprecation warning | `starlette.testclient` deliberately falls back to `httpx` and only warns; `httpx` is used only by the tests, and no compatibility or security problem was found. `httpx2` exists (2.18.0) and is the path if Starlette removes the fallback. |
| `docs/openapi.json` is a saved copy; the running API is authoritative | Offline reading and frontend planning, with documented regeneration steps |
| Docker health check timing left as is (10 s interval, 6 retries) | During a 35-second database outage the container stayed "healthy" while every API request correctly returned 503. A container is reported unhealthy after about a minute of failures. That is acceptable for local use, and the API recovers by itself. |
