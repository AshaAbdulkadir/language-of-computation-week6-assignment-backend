# Language of Computation: Week 6 Assignment (Backend)

**Course:** MSAI-5523, Language of Computation, Lipscomb University
**Module:** 6
**Backend:** Asha Abdulkadir (Python 3.13, FastAPI, PostgreSQL 17 in Docker)
**Frontend:** George (`Georgec4444`), in the separate repository `language-of-computation-week6-assignment-frontend`

A library application for managing books, members, and loans, built on the original goodbooks-10k `books.csv` dataset.

## Status

| Part | State |
|---|---|
| Docker setup, PostgreSQL schema, automatic data loading, health check | Done (merged into `main` through pull request #1) |
| Books, Members, Loans, and Dashboard endpoints | **Not built yet.** Planned for the next stage. |

The only endpoint today is `GET /api/health`. The OpenAPI specification at `http://localhost:8000/openapi.json` always describes exactly what exists.

## What you need

- **Docker Desktop**, running. On Windows it uses WSL 2; Docker Desktop's installer sets this up.
- **Git**.

You do not need Python, PostgreSQL, a `.env` file, or a separate dataset download. Everything runs in containers.

## Start the backend

The same commands work in macOS Terminal and in Windows PowerShell.

1. Clone the repository. If you also have the frontend, clone this next to it, not inside it:

   ```
   git clone https://github.com/AshaAbdulkadir/language-of-computation-week6-assignment-backend.git week6-assignment-backend
   cd week6-assignment-backend
   ```

2. Start Docker Desktop and wait until it says the engine is running.

3. Build and start both services:

   ```
   docker compose up --build
   ```

   The first start downloads the Python and PostgreSQL images, builds the API, creates the database, and loads the 10,000 books. On the development Mac (Apple silicon, images already downloaded) the API reported healthy 17 seconds after starting; loading the data took about one second. A first download takes longer.

4. Check it, in a browser:

   - `http://localhost:8000/api/health` shows `"status":"ok"` and `"books":10000`
   - `http://localhost:8000/docs` is the interactive API documentation
   - `http://localhost:8000/openapi.json` is the specification

To run it in the background instead, use `docker compose up --build -d`, and `docker compose ps` to see both services reported as `healthy`.

## Stop, restart, and reset

| Goal | Command | Data |
|---|---|---|
| Stop | `docker compose down` (or Ctrl+C, then `docker compose down`) | **Kept** |
| Start again | `docker compose up` | Kept. Startup sees the database is initialized and changes nothing. |
| After `git pull` | `docker compose up --build` | Kept |
| **Delete everything** | `docker compose down -v` | **Deleted.** The next start reloads the books and the demonstration data from scratch. |

> **Warning:** `-v` deletes the database volume `week6-library_pgdata` and every change made through the application. Use it only when you deliberately want a fresh database.

## What is in the database on first start

- **10,000 books** from the original `books.csv`, loaded by the unchanged Module 4 ingestion engine under `module4/rules.md` version 1.1. The run's 763 warnings and 11 records needing review are kept in the `ingestion_runs` table.
- **10,000 copies**, one synthetic physical copy per book.
- **6 fictional members** (`@example.edu` addresses) and **10 loans** dated relative to the first-start day, covering on loan, due soon (due today and in 3 days), overdue, returned on time and late, one member at the 5-loan maximum, one suspended member, and one member with no loans.

Restarting never duplicates this data or undoes changes made through the application.

## Ingestion report

To export the stored ingestion log as `ingestion-log.json` and view it in the Module 4 report:

```
docker compose exec api python -m app.ingestion.export_log --output /tmp/ingestion-log.json
docker compose cp api:/tmp/ingestion-log.json ./ingestion-log.json
```

Then open `module4/report.html` in a browser and choose that file. (Copying with `docker compose cp` avoids shell redirection, which can change the file's encoding in Windows PowerShell.)

To check that every stored book still matches the Module 4 engine's output, field by field (read-only):

```
docker compose exec api python -m app.ingestion.reconcile
```

## Run the tests

With the services running:

```
docker compose run --rm api pytest
docker compose run --rm -w /app/module4 api python -m pytest
```

The first command runs the Module 6 tests. They create, use, and drop their own databases whose names end in `_test`, and they fail if the application database changes during the run. The second runs the unchanged 59-case Module 4 regression suite. Recorded results are in `docs/TEST_RESULTS.md`.

## Project layout

```
app/                 FastAPI application
  main.py            app setup; "python -m app.main" initializes the database, then serves
  schema.sql         PostgreSQL tables, constraints, and indexes
  init_db.py         one-time, all-or-nothing initialization
  seed.py            fictional demonstration members and loans
  ingestion/         runs the Module 4 engine in staging; export and reconciliation tools
  routers/           API endpoints
module4/             unchanged Module 4 engine, rules, data, and tests (see module4/PROVENANCE.md)
tests/               Module 6 unit, regression, and integration tests
docs/                decisions, development log, and test results
```

## Notes

- **Local use only.** There is no authentication (decision D14). The API is published only on `127.0.0.1:8000`, and PostgreSQL is not published to the host at all. To inspect the database: `docker compose exec db psql -U library`.
- The database credentials in `docker-compose.yml` are local development values, not secrets. To change them, copy `.env.example` to `.env` (Git ignores it).
- If port 8000 is already in use, stop the other program, or set `API_PORT` in `.env`. The assignment expects 8000.

## Data license and attribution

The book data comes from **goodbooks-10k** by Zygmunt Zając (<https://github.com/zygmuntz/goodbooks-10k>), licensed under the [Creative Commons Attribution-ShareAlike 4.0 International License](https://creativecommons.org/licenses/by-sa/4.0/). `module4/books.csv` is the unmodified original file. Details are in `module4/PROVENANCE.md`.

## Development

Work is developed on feature branches and merged into `main` through pull requests. Decisions are recorded in `docs/ARCHITECTURE_DECISIONS.md` and progress in `docs/DEVELOPMENT_LOG.md`.
