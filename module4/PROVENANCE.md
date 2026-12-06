# Provenance of the Module 4 files

The files in this folder (except this file and `SHA256SUMS`) are unmodified copies from the Module 4 assignment. They are reused so that Module 6 loads books with exactly the rules and engine that were agreed and tested in Module 4 (decisions A1 and D4).

## Source

| Item | Value |
|---|---|
| Repository | `AshaAbdulkadir/language-of-computation-week4-assignment` (public) |
| Branch and commit | `assignment`, `57ff921cccf26ea7c6b5fe13ca03b3387b0a524e` (2026-11-08) |
| How the files were copied | `git show 57ff921:<path>`, read-only; the Module 4 repository was not changed |
| Copied on | 2026-12-06 |

Every copied file was compared, before commit, with both the commit's version and the Module 4 working tree. All matched byte for byte. `SHA256SUMS` lists the SHA-256 of each file, and the test `tests/regression/test_module4_provenance.py` checks them on every run.

| File | Why it is here |
|---|---|
| `ingest.py` | The ingestion engine, run unchanged in SQLite staging when the database is first initialized |
| `rules.md` | The shared ingestion rules, version 1.1, which the engine implements |
| `books.csv` | The original goodbooks-10k dataset: the only file loaded into the application (D4) |
| `books-batch2.csv` | Needed only by the unchanged Module 4 regression tests. Never loaded into the application. |
| `tests/conftest.py`, `tests/test_ingest.py`, `pytest.ini` | The 59-case Module 4 regression suite, run unchanged |
| `test-results.txt` | The recorded Module 4 baseline the regression run is compared with |
| `report.html` | Opens an exported `ingestion-log.json` (see the main README) |

Not copied: the Module 4 `books.db`, `ingestion-log.json`, archive drafts, the partner's database, the reflection, and the earlier test result files. They are not needed and are not part of the reused engine.

## Authorship

- `ingest.py`, the tests, `report.html`, and `test-results.txt`: Asha Abdulkadir, Module 4.
- `rules.md`: the shared specification agreed by Asha Abdulkadir and George (`Georgec4444`) for Module 4, as stated in its header.

## Dataset license and attribution

`books.csv` and `books-batch2.csv` derive from **goodbooks-10k** by Zygmunt Zając, <https://github.com/zygmuntz/goodbooks-10k>. That repository states:

> This work is licensed under the Creative Commons Attribution-ShareAlike 4.0 International License.

License: <https://creativecommons.org/licenses/by-sa/4.0/>. `books.csv` is redistributed here unchanged (SHA-256 `4d21d0e0433128657c752e3a3d0405ac0ec11675d6c70c64cb0abf4ab1acb76a`, identical to the upstream file). `books-batch2.csv` is a course-supplied file in the same format, used only for testing. Both data files remain under CC BY-SA 4.0.

## Verification

- `SHA256SUMS` is checked on every test run (`tests/regression/test_module4_provenance.py`) and was confirmed on fresh clones on 2026-12-06.
- `books-batch2.csv` has CRLF line endings. `.gitattributes` exempts this folder from line-ending conversion, so every clone receives the bytes exactly as copied.
- The unchanged 59-case Module 4 suite passes in the container (Python 3.13) and on the original host (Python 3.9), with the same test names and outcomes as `test-results.txt`.
- `report.html`, byte-identical to the Module 4 original, opened an `ingestion-log.json` exported from PostgreSQL in headless Google Chrome 153. It showed 1 run: 10,000 read, 10,000 loaded, 763 warnings, 741 rows with warnings, and 15,849 repairs.
