# API Contract

**Status:** implemented and validated, 2026-12-06 (Steps 4 and 5).
**Source of truth:** the running application's `http://localhost:8000/openapi.json` (OpenAPI 3.1, "Library API" 1.0.0; 10 paths, 17 operations, 24 schemas) and interactive docs at `http://localhost:8000/docs`. A copy is saved in `docs/openapi.json` (regeneration steps are in the README). This document explains the contract; if they ever disagree, the running specification is what the code does.

## Conventions

| Topic | Rule |
|---|---|
| Base path | Every endpoint starts with `/api`. The specification stays at `/openapi.json`. |
| Format | JSON. Request bodies reject unknown fields with 422 (they are never silently ignored). Strings are trimmed. |
| Dates | Calendar dates are ISO 8601 `YYYY-MM-DD`. Timestamps are ISO 8601 with an offset. |
| Today | The server's date in `America/Chicago` (A6). Responses that depend on it include `as_of`. |
| Authentication | None. Local academic use only, bound to `127.0.0.1` (D14). |
| CORS | Allowed origins: `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173`, `http://127.0.0.1:4173`. Methods GET, POST, PATCH, DELETE; header `Content-Type`. No Vite proxy is needed. |
| IDs | Positive integers up to 2147483647. Anything else in a path or query is 422. |

### Pagination and sorting (D9)

List endpoints accept `page` (from 1, default 1) and `page_size` (1 to 100, default 25), and return:

```json
{"page": 1, "page_size": 25, "total": 10000, "total_pages": 400, "items": [ ... ]}
```

A page past the end returns 200 with `"items": []` and the real totals. `sort` takes an allow-listed field and `order` is `asc` or `desc`. The primary key always breaks ties, so the order is deterministic. Unknown publication years and unreturned `returned_on` values sort last in both directions.

**Consistency (S7):** every list request runs in one read-only REPEATABLE READ transaction, so `items`, `total`, and (for loans) `counts` describe the same snapshot. The dashboard is a single statement.

### Search (B5)

`q` (up to 200 characters) is split on whitespace; **every word must match at least one field**, case-insensitively, as a substring. `%`, `_`, and `\` match literally.

| Endpoint | A word matches |
|---|---|
| Books | title, authors; a whole number of up to 4 digits (with optional minus sign) also matches `publication_year` exactly; an ISBN-shaped word (hyphens allowed) also matches the cleaned ISBN-10 or ISBN-13 exactly. An ISBN typed with spaces between its groups is matched as a whole. |
| Members | first name, last name, email |
| Loans | book title, authors, member first name, last name, email |

Accents are not folded ("Bronte" does not match "Brontë").

### Error format (D11)

Every 4xx and 5xx response, including 503 from the health check (S3):

```json
{"error": {"code": "loan_limit_reached",
           "message": "Member 1 already has 5 unreturned loans, the maximum.",
           "details": []}}
```

For 422, `details` lists each problem: `{"location": "body" | "query" | "path", "field": "isbn", "message": "..."}`.

| Status | `error.code` |
|---|---|
| 404 | `not_found` |
| 405 | `method_not_allowed` |
| 409 | `isbn_taken`, `imported_book_locked`, `book_identity_locked`, `book_has_loan_history`, `email_taken`, `member_has_loan_history`, `member_not_active`, `loan_limit_reached`, `already_borrowing_book`, `no_copy_available`, `loan_already_returned` |
| 422 | `validation_error` |
| 500 | `internal_error` (no internal detail is returned) |
| 503 | `database_unavailable`, `database_not_initialized` (health only) |

**Documented per operation.** In `/openapi.json`, every operation lists 500 and 503, and each lists exactly the 404, 409, and 422 responses it can return. Every listed error uses the `ErrorResponse` schema. A test triggers each documented 404, 409, and 422 for every operation with a real request, and triggers 500 and 503 for all 17 operations. A 404 for an unknown path and a 405 for a wrong method come from routing and are not listed per operation.

**When the database is down**, every endpoint returns 503 `database_unavailable`. A request waits up to 3 seconds for a connection before answering (the health check answers at once). The API recovers by itself as soon as the database is back; no restart is needed.

### Exception: rejected CORS preflight requests

One response does **not** use the JSON error format. When a browser sends a CORS preflight (`OPTIONS`) from an origin that is not on the allowed list, Starlette's CORS middleware answers `400` with the plain-text body `Disallowed CORS origin`, before the request reaches the application. This happens only for origins that are not allowed, so the frontend at an approved origin never sees it. In the browser it shows up as a network failure ("Failed to fetch"), not as an HTTP response the page can read. Simple requests (such as a `GET` without custom headers) from an unapproved origin reach the API, but the browser hides the response because `Access-Control-Allow-Origin` is absent.

## Endpoints

### Health and dashboard

| Method and path | Purpose | Success |
|---|---|---|
| `GET /api/health` | Database-aware health (D16) | 200 `{"status":"ok","database":"ok","initialized":true,"books":10000,"as_of":"2026-12-06"}` |
| `GET /api/dashboard` | All statistics from PostgreSQL | 200, below |
| `GET /api/ingestion/runs` | Counts for each `books.csv` ingestion run | 200, list of runs with `rows_read`, `loaded`, `updated`, `skipped`, `rejected`, `warnings`, `review` |

```json
{"as_of": "2026-12-06",
 "books": {"titles": 10000, "copies": 10000, "available_copies": 9992},
 "members": {"total": 6, "active": 5, "suspended": 1},
 "loans": {"all": 10, "active": 8, "on_loan": 4, "due_soon": 2, "overdue": 2, "returned": 2}}
```

### Books

| Method and path | Parameters or body | Success | Errors |
|---|---|---|---|
| `GET /api/books` | `q`, `year` (-5000 to 2100), `available` (true/false), `sort` = `title` (default), `authors`, `publication_year`, `book_id`; `order`; `page`; `page_size` | 200 page of books | 422 |
| `GET /api/books/{book_id}` | | 200 book detail | 404, 422 |
| `POST /api/books` | `{"title", "authors", "isbn"?, "publication_year"?}` | 201 detail, `Location` header; one physical copy is created | 409 `isbn_taken`; 422 |
| `PATCH /api/books/{book_id}` | Any of the fields listed in the book's `editable_fields`; `isbn: null` removes the ISBN, `publication_year: null` means unknown | 200 detail | 404; 409 `imported_book_locked`, `book_identity_locked`, `isbn_taken`; 422 (also for an empty body) |
| `DELETE /api/books/{book_id}` | | 204 (its copies are deleted with it) | 404; 409 `imported_book_locked`, `book_has_loan_history`; 422 |

Book list item:

```json
{"book_id": 1, "source": "csv", "title": "The Hunger Games (The Hunger Games, #1)", "authors": "Suzanne Collins",
 "isbn_10": "0439023483", "isbn_13": "9780439023481", "publication_year": 2008, "language_code": "eng",
 "average_rating": "4.34", "small_image_url": "https://images.gr-assets.com/books/1447303603s/2767052.jpg",
 "total_copies": 1, "available_copies": 0}
```

Book detail adds `raw` (the 22 goodbooks-10k supplier fields besides `book_id`, exactly as stored, for imported books; `null` for manual books), `has_loan_history`, `editable_fields`, and `deletable`. Use the last two to show or hide Edit and Delete.

| Book | `editable_fields` | `deletable` |
|---|---|---|
| Imported (`source: "csv"`) | `[]` | false |
| Manual, never lent | `["title","authors","isbn","publication_year"]` | true |
| Manual, with loan history | `["publication_year"]` | false |

`publication_year` is an integer; negative means BCE (B4); `null` means unknown. `average_rating` is the supplier's text.

### Members

| Method and path | Parameters or body | Success | Errors |
|---|---|---|---|
| `GET /api/members` | `q`, `status` (`active`/`suspended`), `sort` = `last_name` (default), `first_name`, `email`, `member_since`, `member_id`; `order`; `page`; `page_size` | 200 page with `as_of` | 422 |
| `GET /api/members/{member_id}` | | 200 detail | 404, 422 |
| `POST /api/members` | `{"first_name", "last_name", "email", "phone"?}` | 201 detail, `Location`; `status` is `active`, `member_since` is today | 409 `email_taken`; 422 |
| `PATCH /api/members/{member_id}` | Any of `first_name`, `last_name`, `email`, `phone` (null or "" removes it), `status` | 200 detail | 404; 409 `email_taken`; 422 |
| `DELETE /api/members/{member_id}` | | 204 | 404; 409 `member_has_loan_history`; 422 |

```json
{"member_id": 1, "first_name": "Avery", "last_name": "Brooks", "full_name": "Avery Brooks",
 "email": "avery.brooks@example.edu", "phone": null, "member_since": "2025-11-01", "status": "active",
 "active_loans": 5, "overdue_loans": 1}
```

Detail adds `has_loan_history` and `deletable`. Emails are stored lowercased and are unique ignoring case.

### Loans

| Method and path | Parameters or body | Success | Errors |
|---|---|---|---|
| `GET /api/loans` | `status` = `all` (default), `active`, `on_loan`, `due_soon`, `overdue`, `returned`; `q`; `member_id`; `book_id`; `sort` = `due_on` (default), `checked_out_on`, `returned_on`, `loan_id`; `order`; `page`; `page_size` | 200 page with `as_of` and `counts` | 422 |
| `GET /api/loans/{loan_id}` | | 200 loan | 404, 422 |
| `POST /api/loans` | `{"book_id", "member_id"}` only (B8) | 201 loan, `Location` | 404 (book or member); 409 `member_not_active`, `loan_limit_reached`, `already_borrowing_book`, `no_copy_available`; 422 (including any `due_on` or `checked_out_on` field) |
| `POST /api/loans/{loan_id}/return` | no body | 200 loan with `returned_on` = today | 404; 409 `loan_already_returned`; 422 |

```json
{"loan_id": 11, "status": "on_loan", "checked_out_on": "2026-12-06", "due_on": "2026-12-20",
 "returned_on": null, "days_overdue": 0, "copy_id": 500,
 "book": {"book_id": 500, "title": "The Princess Diaries (The Princess Diaries, #1)", "authors": "Meg Cabot"},
 "member": {"member_id": 6, "full_name": "Farah Haddad", "email": "farah.haddad@example.edu"}}
```

**Status tab counts (B6):** the list response's `counts` (`all`, `active`, `on_loan`, `due_soon`, `overdue`, `returned`) apply the same `q`, `member_id`, and `book_id` filters as the list but **ignore `status`, `page`, and `page_size`**, so every tab can show a complete, search-aware count from one request.

## George's findings

| Finding | Resolution in the API |
|---|---|
| **B4** Years before year 1 | `publication_year` is an integer. Negative means BCE (31 books, earliest -1750, The Epic of Gilgamesh). `null` means unknown (21 books). Year 0 is rejected on input. Format for display in the frontend, for example "1750 BCE". |
| **B5** Search limits | Server-side search: words across different fields combine; ISBNs with hyphens or spaces match; years match as a word or with `year=`. Dates are not searchable; sort loans by date instead. |
| **B6** Tab counts ignore search | `counts` honors `q`, `member_id`, and `book_id`, and ignores status and paging. |
| **B8** Past due dates | The client cannot send dates. The server sets `checked_out_on` = today and `due_on` = today + 14. Show the due date as read-only. |

## Differences from the Step 2 proposal

| Difference | Reason | Frontend impact |
|---|---|---|
| Dashboard `loans` also includes `all`, and uses the same `LoanCounts` shape as the loans list | One shape for both places | Additive |
| Book and member details include `has_loan_history` | Explains why `deletable` is false | Additive |
| New 409 code `book_identity_locked` | Safeguard S2 (manual books keep their identity once lent) | Handle like the other 409 codes: show `message` |
| `raw` is `null` for manual books and omits `book_id` | Manual books have no supplier record; `book_id` is already top-level | Read `raw` only for imported books |
| Members list includes `as_of` | `overdue_loans` depends on the date | Additive |
| `q` is limited to 200 characters rather than 10 words | Simpler and equally protective | None in practice |
| `GET /api/ingestion/runs` implemented (was optional) | Cheap, and makes the preserved warning counts visible | Optional to use |
| 405 `method_not_allowed` documented | Completes the error code list | None |
| CORS preflight from an origin that is not allowed gets Starlette's plain-text `400 Disallowed CORS origin`, not the JSON error body | Produced by the CORS middleware before the application runs (see the exception above) | None for the approved origins |
| Every operation documents 500 and 503 (added in Step 5) | The Step 4 specification listed 503 but not 500 | None: documentation only |
