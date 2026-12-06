# Architecture Decisions

**Project:** Module 6 library backend (MSAI-5523)
**Owner:** Asha Abdulkadir
**Status of this record:** 2026-12-06, end of the foundation step

Decisions D1 to D18 were approved after discovery. Decisions A1 to A12 were proposed in the Step 2 design and approved, together with ten required safeguards, recorded here as S1 to S10. (They are numbered S so they cannot be confused with the clarifications C1 to C9 in `module4/rules.md`.)

**State** says where each decision stands in the code: **Implemented** (in this branch, with evidence), **Planned** (for the API step), or **Policy** (a working rule, not code).

## Approved decisions D1 to D18

| # | Decision | State | Where |
|---|---|---|---|
| D1 | Feature branches and pull requests merged into `main`, for Module 6 only. Earlier assignments keep their own branch policies. | Policy | `feature/foundation`; nothing merged without review |
| D2 | GitHub account `AshaAbdulkadir` | Implemented | Repository owner |
| D3 | Separate `book_copies` table; one synthetic copy per imported book | Implemented | `app/schema.sql`, `app/init_db.py` |
| D4 | Preserve Module 4 `rules.md` v1.1; load only the original 10,000-row `books.csv` | Implemented | `module4/`, `app/ingestion/loader.py` |
| D5 | 14-day loans, due soon within 3 days, at most 5 active loans per member, no late fees | Partly: seed data follows it; enforcement Planned | `app/seed.py` |
| D6 | Controlled book and member CRUD that protects identity, referential integrity, and loan history | Database protections Implemented; endpoints Planned | `app/schema.sql` |
| D7 | Synthetic members and loans covering the loan statuses; repeatable, no duplicates | Implemented | `app/seed.py` |
| D8 | Explicit CORS for approved local frontend origins | Implemented | `app/main.py`, `docker-compose.yml` |
| D9 | Server-side pagination and search | Planned | |
| D10 | ISO 8601 dates | Implemented for health; Planned for the rest | |
| D11 | One documented JSON error format | Implemented | `app/errors.py` |
| D12 | Named PostgreSQL volume | Implemented | `week6-library_pgdata` |
| D13 | Automatic, repeatable, idempotent initialization | Implemented | `app/init_db.py` |
| D14 | No authentication; local use only | Implemented | API bound to `127.0.0.1`; database not published |
| D15 | Multi-architecture images, LF line endings | Implemented | `Dockerfile`, `.gitattributes`, no shell scripts |
| D16 | Database-aware health endpoint | Implemented | `app/routers/health.py` |
| D17 | Backend computes availability, statuses, and counts | Planned; no status is stored | `app/schema.sql` |
| D18 | Preserve Module 4 regression coverage; add API and PostgreSQL tests | Implemented for the foundation | `tests/`, `module4/tests/` |

## Design decisions A1 to A12

| # | Decision | State | Notes |
|---|---|---|---|
| A1 | Run the **unchanged** Module 4 engine in temporary SQLite staging, then copy the result into PostgreSQL | Implemented | Reuses the tested rules instead of rewriting them. PostgreSQL is the only database the API uses. |
| A2 | Imported books are locked: their identity fields cannot be edited and they cannot be deleted. Manual books are managed (see S2). | Planned (API step) | Database supports it with `source`. |
| A3 | Member status is `active` or `suspended` | Implemented | CHECK constraint |
| A4 | Overdue loans count toward the 5-loan limit; no other block | Planned | |
| A5 | A member cannot hold two copies of the same book at once | Planned | |
| A6 | "Today" is the date in `America/Chicago` | Implemented | `APP_TIMEZONE`; also `TZ`, so Module 4 log times are local |
| A7 | Manually entered invalid ISBNs are rejected (422), not repaired | Planned | |
| A8 | Manual publication year: -3000 to the current year, not 0 | Planned (API); database allows -5000 to 2100 so imported data is never rejected | |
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

An attempt to change a locked field returns `409` with a specific error code. *Planned; recorded here as the rule.*

**S3. The health endpoint's 503 follows the error contract.** `{"error": {"code": "database_unavailable" or "database_not_initialized", "message": ..., "details": []}}`. *Implemented and tested.*

**S4. Tests cannot modify the operational database.** (1) Name guard as in S1. (2) The app under test is always built with an explicit test database URL. (3) An automatic session fixture fingerprints the operational database read-only before and after the test session (row counts, newest timestamps, and initialization markers) and fails if they differ. *Implemented and tested.*

**S5. Logical reconciliation, not file checksums.** `app/ingestion/reconcile.py` compares every staging field with the PostgreSQL field. The only normalization is explicit: integer columns compared as integers, and every text column compared exactly, so an empty string never equals NULL. *Implemented; also shown to detect deliberate changes.*

**S6. Provenance, licensing, and publication suitability.** Module 4 files were copied from commit `57ff921` with SHA-256 records (`module4/PROVENANCE.md`, `module4/SHA256SUMS`). The source repository is already public. The dataset is CC BY-SA 4.0 and is attributed in the README and the provenance file. No credentials, private files, or unrelated coursework are included. *Implemented.*

**S7. Dashboard and pagination counts are internally consistent.** Planned approach for the API step: each response computes its counts and its page from the same read-only, repeatable-read transaction, so totals and items describe one snapshot. *Planned.*

**S8. Architecture decisions and development log.** This file and `docs/DEVELOPMENT_LOG.md`. *Implemented.*

**S9. No silent removal of approved functionality.** CRUD and ingestion reporting stay in scope. The optional `GET /api/ingestion/runs` may be deferred; the export command already meets the reporting requirement. *Policy.*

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
