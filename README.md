# Language of Computation: Week 6 Assignment (Backend)

**Course:** MSAI-5523, Language of Computation, Lipscomb University
**Module:** 6
**Backend:** Asha Abdulkadir (Python 3.13, FastAPI, PostgreSQL 17 in Docker)
**Frontend:** George (`Georgec4444`), in the separate repository `language-of-computation-week6-assignment-frontend`

A library application for managing books, members, and loans, built on the original goodbooks-10k `books.csv` dataset.

| | |
|---|---|
| API | `http://localhost:8000` |
| Interactive documentation (Swagger UI) | `http://localhost:8000/docs` |
| OpenAPI specification (authoritative) | `http://localhost:8000/openapi.json` |
| Frontend guide | [`docs/FRONTEND_INTEGRATION.md`](docs/FRONTEND_INTEGRATION.md) |

## Status

| Part | State |
|---|---|
| Docker setup, PostgreSQL schema, automatic data loading, health check | Done |
| Books, members, loans, and dashboard API (17 operations) | Done |
| Tested on macOS (Apple silicon) | Yes: 164 Module 6 tests and the 59 Module 4 regression tests pass |
| Tested on Windows | Yes: on 2026-12-06 George followed the Windows steps below exactly on Windows 11 (WSL 2), and all 223 tests passed (164 Module 6, 59 Module 4). See [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md#windows-verification-by-george-2026-12-06). |

## Prerequisites

| | macOS | Windows 10 or 11 |
|---|---|---|
| Docker | [Docker Desktop](https://www.docker.com/products/docker-desktop/), running | Docker Desktop with the WSL 2 backend (the installer sets it up; a restart may be needed), running |
| Git | Included with the Xcode command line tools (`xcode-select --install`) | [Git for Windows](https://git-scm.com/download/win) |
| Terminal | Terminal | PowerShell |

You do **not** need Python, PostgreSQL, Node, a `.env` file, or a separate dataset download. Everything runs in containers. The same `git` and `docker` commands work in both terminals.

## Start the backend

1. **Clone** the repository. If you also have the frontend, clone this one next to it, never inside it:

   ```
   git clone https://github.com/AshaAbdulkadir/language-of-computation-week6-assignment-backend.git week6-assignment-backend
   cd week6-assignment-backend
   ```

2. **Start Docker Desktop** and wait until it reports that the engine is running.

3. **Build and start** both services:

   ```
   docker compose up --build
   ```

   The first start downloads the Python and PostgreSQL base images (a few hundred MB), installs the Python packages, creates the database, and loads the books. On the development Mac, with the base images already downloaded, an uncached build took about 9 seconds and the API was healthy about 11 seconds after starting; loading the data itself takes about one second. A computer that has never downloaded the base images will take longer, depending on its connection. As one observed example, not a guarantee: on George's Windows computer, with no base images yet, the API was healthy 32 seconds after the first `docker compose up --build -d`.

   To run in the background instead: `docker compose up --build -d`. Then `docker compose ps` should show both `week6-library-api-1` and `week6-library-db-1` as `healthy`.

4. **Check it.** Open `http://localhost:8000/api/health` in a browser. You should see:

   ```json
   {"status":"ok","database":"ok","initialized":true,"books":10000,"as_of":"..."}
   ```

   From a terminal instead: `curl http://localhost:8000/api/health` (macOS) or `Invoke-RestMethod http://localhost:8000/api/health` (PowerShell).

5. **Explore the API** at `http://localhost:8000/docs`, where every endpoint can be tried in the browser.

## Stop, restart, and reset

| Goal | Command | Data |
|---|---|---|
| Stop (foreground) | Ctrl+C, then `docker compose down` | **Kept** |
| Stop (background) | `docker compose down` | **Kept** |
| Start again | `docker compose up` (add `-d` for background) | Kept. Startup sees the database is initialized and changes nothing. |
| After `git pull` | `docker compose up --build` | Kept |
| **Delete all data** | `docker compose down -v` | **Deleted.** The next start reloads the books and the demonstration data from scratch. |

> **Warning: `docker compose down -v` is destructive.** It deletes the database volume `week6-library_pgdata`, including every member, loan, and book added through the application. Use it only when you deliberately want a fresh database. It cannot be undone.

## What is in the database

| Data | Origin | Amount on first start |
|---|---|---|
| **Books** | The original assigned dataset: goodbooks-10k `books.csv`, unmodified (`module4/books.csv`). Loaded by the unchanged Module 4 ingestion engine under `module4/rules.md` v1.1. All 23 source columns are kept; cleaned ISBNs and a numeric `publication_year` are added. | 10,000 |
| **Ingestion log** | Produced by that ingestion run | 1 run: 763 warnings, 11 records for review, 15,849 repairs |
| **Physical copies** | **Synthetic.** The dataset has no inventory, so one copy is created per imported book. | 10,000 |
| **Members** | **Synthetic, fictional people** with `@example.edu` addresses | 6 |
| **Loans** | **Synthetic demonstration loans**, dated relative to the day the database was first created, covering every status | 10 (8 unreturned) |

Books, members, and loans added through the API are stored alongside this data. Restarting never duplicates the initial data or undoes changes.

Because demonstration loans are dated from the first start, their statuses move as days pass (a loan "due soon" becomes "overdue"). That is the intended behavior of computed statuses.

## API at a glance

| Area | Endpoints |
|---|---|
| Health | `GET /api/health` |
| Dashboard | `GET /api/dashboard`, `GET /api/ingestion/runs` |
| Books | `GET /api/books`, `GET /api/books/{book_id}`, `POST /api/books`, `PATCH /api/books/{book_id}`, `DELETE /api/books/{book_id}` |
| Members | `GET /api/members`, `GET /api/members/{member_id}`, `POST /api/members`, `PATCH /api/members/{member_id}`, `DELETE /api/members/{member_id}` |
| Loans | `GET /api/loans`, `GET /api/loans/{loan_id}`, `POST /api/loans`, `POST /api/loans/{loan_id}/return` |

- **Lists:** paginated (`page`, and `page_size` up to 100) and searched on the server (`q`).
- **Loans:** last 14 days, and a member may hold 5 unreturned loans. Statuses (`on_loan`, `due_soon`, `overdue`, `returned`) are computed from today's date in America/Chicago.
- **Books:** imported books are read-only. Books added through the API can be edited and deleted until they are first lent; after that, only their publication year can change.
- **Errors:** always look like `{"error": {"code", "message", "details"}}`.
- **Access:** there is no login. This is a local application, published only on `127.0.0.1`.

Details: [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md) and [`docs/BUSINESS_RULES.md`](docs/BUSINESS_RULES.md).

## OpenAPI specification

The **running API is the authoritative specification**: `http://localhost:8000/openapi.json`. A copy is saved in [`docs/openapi.json`](docs/openapi.json) for offline reading. To regenerate the copy after changing the API (with the backend running):

```
docker compose exec api python -c "import json, urllib.request; spec = json.load(urllib.request.urlopen('http://127.0.0.1:8000/openapi.json')); open('/tmp/openapi.json', 'w', encoding='utf-8').write(json.dumps(spec, indent=2, ensure_ascii=False) + '\n')"
docker compose cp api:/tmp/openapi.json docs/openapi.json
```

## Ingestion report

To export the stored ingestion log and view it in the original Module 4 report:

```
docker compose exec api python -m app.ingestion.export_log --output /tmp/ingestion-log.json
docker compose cp api:/tmp/ingestion-log.json ./ingestion-log.json
```

Then open `module4/report.html` in a browser and choose `ingestion-log.json`. (`docker compose cp` avoids shell redirection, which in Windows PowerShell can change the file's encoding.)

To check, read-only, that every stored book still matches the Module 4 engine's output field by field:

```
docker compose exec api python -m app.ingestion.reconcile
```

## Run the tests

With Docker running (the commands start the database if needed):

```
docker compose run --rm api pytest
docker compose run --rm -w /app/module4 api python -m pytest
```

- **The first command runs the 164 Module 6 tests.** They create, use, and drop their own databases whose names end in `_test`. They never send requests to the application database, and they fail if it changes during the run.
- **The second runs the unchanged 59-case Module 4 regression suite.**
- **On Windows, run both commands in PowerShell.** In Git Bash the second command fails before any test runs, because Git Bash rewrites the container folder `/app/module4` into a Windows path.
- Recorded results are in [`docs/TEST_RESULTS.md`](docs/TEST_RESULTS.md).

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `Cannot connect to the Docker daemon` or `docker: command not found` | Docker Desktop is not running or not installed. Start it and wait until the engine is running. |
| `docker` is not recognized (Windows), right after installing Docker Desktop | The terminal was opened before Docker was installed, so it has not picked up the new command. Close it and open a new PowerShell window. |
| `port is already allocated` or `address already in use` for 8000 | Another program uses port 8000. Find it with `lsof -nP -iTCP:8000 -sTCP:LISTEN` (macOS) or `Get-NetTCPConnection -LocalPort 8000 -State Listen` (PowerShell) and stop it. Alternatively set `API_PORT=8001` in a `.env` file (copy `.env.example`), but the frontend and the assignment expect 8000. |
| Health shows `503` with `database_unavailable` | The database container is not running or not ready. Check `docker compose ps` and `docker compose logs db`. The API recovers by itself within seconds once the database is back. |
| Health shows `503` with `database_not_initialized` | Initialization did not finish. Check `docker compose logs api` for the error; the next start retries cleanly. |
| `docker compose logs api` says "Database already initialized" | Normal on every start after the first. Nothing was changed. |
| Startup stops with "schema version ... but this code expects ..." | The volume was created by an older, incompatible version. Only if you accept losing its data: `docker compose down -v`, then `docker compose up --build`. |
| The first start is slow | Docker is downloading the base images. Later starts take seconds. |
| `TEST_DATABASE_URL is not set` when running tests | Run the tests through `docker compose run --rm api pytest`, not directly on your computer. |
| The browser blocks requests from the frontend (CORS) | The frontend must be served from `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`, or `http://127.0.0.1:4173`. |

## Project layout

```
app/                 FastAPI application
  main.py            app setup; "python -m app.main" initializes the database, then serves
  routers/           API endpoints (HTTP layer)
  services/          business rules and SQL
  schemas/           request and response models
  rules.py           loan period, limits, and other business constants
  schema.sql         PostgreSQL tables, constraints, and indexes
  init_db.py         one-time, all-or-nothing initialization
  seed.py            fictional demonstration members and loans
  ingestion/         runs the Module 4 engine in staging; export and reconciliation tools
module4/             unchanged Module 4 engine, rules, data, and tests (see module4/PROVENANCE.md)
tests/               Module 6 unit, regression, integration, and API tests
docs/                contract, rules, decisions, development log, test results, OpenAPI copy
```

## Notes

- **Local use only.** No authentication (decision D14). The API is published only on `127.0.0.1:8000`; PostgreSQL is not published to the host. To inspect the database: `docker compose exec db psql -U library`.
- **Credentials.** The database credentials in `docker-compose.yml` are local development values, not secrets. To change them, copy `.env.example` to `.env` (Git ignores it).

## Data license and attribution

The book data comes from **goodbooks-10k** by Zygmunt Zając (<https://github.com/zygmuntz/goodbooks-10k>), licensed under the [Creative Commons Attribution-ShareAlike 4.0 International License](https://creativecommons.org/licenses/by-sa/4.0/). `module4/books.csv` is the unmodified original file. Details are in [`module4/PROVENANCE.md`](module4/PROVENANCE.md).

## Development

Work is developed on feature branches and merged into `main` through reviewed pull requests. Decisions are in [`docs/ARCHITECTURE_DECISIONS.md`](docs/ARCHITECTURE_DECISIONS.md) and progress in [`docs/DEVELOPMENT_LOG.md`](docs/DEVELOPMENT_LOG.md).
