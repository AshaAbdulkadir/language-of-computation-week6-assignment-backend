# Frontend Integration Guide (for George)

Everything the React frontend needs to integrate with the backend. The running API's `http://localhost:8000/openapi.json` is authoritative; `docs/openapi.json` is a saved copy. Full details: `docs/API_CONTRACT.md` and `docs/BUSINESS_RULES.md`.

## 1. Get the backend running

| | |
|---|---|
| Repository | `https://github.com/AshaAbdulkadir/language-of-computation-week6-assignment-backend` (public) |
| Branch | `main` |
| GitHub account to invite to the frontend repository | `AshaAbdulkadir` |

From the folder that **contains** your frontend folder (PowerShell):

```
git clone https://github.com/AshaAbdulkadir/language-of-computation-week6-assignment-backend.git week6-assignment-backend
cd week6-assignment-backend
docker compose up --build
```

Result:

```
language-of-computation/
├── week6-assignment-frontend/   (your repository)
└── week6-assignment-backend/    (this repository)
```

- **Prerequisite:** Docker Desktop with WSL 2, running. No `.env`, no Python, no dataset download, and no setup step.
- **First start:** `books.csv` loads automatically. The load takes about one second; the first start overall is dominated by downloading the base images.
- **Check:** `http://localhost:8000/api/health` should show `"status":"ok"` and `"books":10000`.
- **Explore:** `http://localhost:8000/docs` (Swagger UI) lets you try every endpoint.
- **Stop:** `docker compose down` keeps the data. **`docker compose down -v` deletes all data**; use it only to deliberately start over.
- **Windows status:** the backend has been verified on macOS (Apple silicon) only. **Please follow the README's Windows steps exactly and report anything that does not work as written.** The images are published for amd64, and line endings are forced to LF, but this has not yet been run on Windows.
  - **Update, 2026-12-06:** done. George followed the README's Windows steps exactly on Windows 11 (WSL 2); they worked as written, and all 223 tests passed. George's three suggestions (a troubleshooting row for "`docker` is not recognized", a Git Bash warning, and the README status line) are now in the README. Details: [`TEST_RESULTS.md`](TEST_RESULTS.md#windows-verification-by-george-2026-12-06).

## 2. URLs, authentication, and CORS

| | |
|---|---|
| Backend base URL | `http://localhost:8000` (suggested `VITE_API_BASE_URL=http://localhost:8000`) |
| OpenAPI specification | `http://localhost:8000/openapi.json` |
| Swagger UI | `http://localhost:8000/docs` |
| Authentication | **None.** No login, token, or key. |
| CORS: allowed origins | `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:4173` (vite preview), `http://127.0.0.1:4173` |
| CORS: allowed methods and headers | GET, POST, PATCH, DELETE; header `Content-Type` |
| Vite proxy | **Not needed.** Call `http://localhost:8000` directly. |

CORS was verified in a real browser (headless Chrome 153):
- From `http://localhost:5173`, a GET returned 200 and a JSON POST returned 201.
- From an unlisted origin, both were blocked.

## 3. Your interface mapped to the API

### Endpoint inventory (your checklist, section 2)

| What the frontend needs to do | Endpoint | Exists |
|---|---|---|
| List books | `GET /api/books` | Yes |
| Add a book | `POST /api/books` | Yes (creates one copy) |
| Edit a book | `PATCH /api/books/{book_id}` | Yes, only fields in `editable_fields` |
| Delete a book | `DELETE /api/books/{book_id}` | Yes, only when `deletable` is true |
| List members | `GET /api/members` | Yes |
| Add a member | `POST /api/members` | Yes |
| Edit a member | `PATCH /api/members/{member_id}` | Yes (including `status`) |
| Remove a member | `DELETE /api/members/{member_id}` | Yes, only when `deletable` is true |
| List loans | `GET /api/loans` | Yes |
| Check out a book | `POST /api/loans` | Yes |
| Mark a loan returned | `POST /api/loans/{loan_id}/return` | Yes |
| Dashboard counts | `GET /api/dashboard` | Yes |
| Search or filtering by the backend | `q` on every list; plus `year`, `available`, `status`, `member_id`, `book_id` | Yes |
| (extra) Book, member, or loan detail | `GET /api/books/{id}`, `/api/members/{id}`, `/api/loans/{id}` | Yes |
| (extra) Ingestion run counts | `GET /api/ingestion/runs` | Yes, optional |

### Field names (your `sampleData.js` placeholders, then the real names)

**Books** (`GET /api/books` items):

| Placeholder | Real field | Notes |
|---|---|---|
| `id` | `book_id` | Imported books 1 to 10000; books you add start at 1000000 |
| `title` | `title` | Often includes the series, for example "(The Hunger Games, #1)" |
| `author` | `authors` | One string, possibly several names: "J.K. Rowling, Mary GrandPré" |
| `isbn` | `isbn_13` and `isbn_10` | Either can be `null` (723 books have no valid ISBN-10, 738 no ISBN-13). Show `isbn_13`, falling back to `isbn_10`. |
| `year` | `publication_year` | Integer. **Negative means BCE**; `null` means unknown (B4). |
| `available`, `total` | `available_copies`, `total_copies` | Computed by the backend |
| (new) | `source` | `"csv"` (imported) or `"manual"` (added through the API) |
| (new) | `language_code`, `average_rating`, `small_image_url` | May be `null`; `average_rating` is text such as `"4.34"` |

Book detail (`GET /api/books/{book_id}`) adds:
- `raw`: the original supplier fields, imported books only.
- `has_loan_history`.
- `editable_fields`, and `deletable`.

**Members:**

| Placeholder | Real field | Notes |
|---|---|---|
| `id` | `member_id` | |
| `name` | `full_name` (read); `first_name` and `last_name` (forms) | |
| `email` | `email` | Stored lowercase; unique ignoring case |
| `memberSince` | `member_since` | `YYYY-MM-DD` |
| `activeLoans` | `active_loans` | Unreturned loans, overdue included; also `overdue_loans` |
| `status` (`active`/`inactive`) | `status`: **`active` or `suspended`** | Please rename "inactive" to "suspended" |
| (new) | `phone` | Optional, may be `null` |

**Loans:**

| Placeholder | Real field |
|---|---|
| `id` | `loan_id` |
| `bookTitle` | `book.title` (also `book.book_id`, `book.authors`) |
| `memberName` | `member.full_name` (also `member.member_id`, `member.email`) |
| `checkedOut` | `checked_out_on` |
| `due` | `due_on` |
| `returned` | `returned_on` (`null` until returned) |
| `status` | `status`: `on_loan`, `due_soon`, `overdue`, `returned` (the same four values you used) |
| (new) | `days_overdue`, `copy_id` |

### Loans tabs

| Your tab | Request | Count to show |
|---|---|---|
| All | `GET /api/loans?status=all` | `counts.all` |
| Checked out | `GET /api/loans?status=active` | `counts.active` (= on_loan + due_soon + overdue) |
| Overdue | `GET /api/loans?status=overdue` | `counts.overdue` |
| Returned | `GET /api/loans?status=returned` | `counts.returned` |

`counts` also has `on_loan` and `due_soon`. It honors `q`, `member_id`, and `book_id`, and ignores `status`, `page`, and `page_size`, so all tab counts are correct from any one request (B6).

### Dashboard cards

`GET /api/dashboard`:

```json
{"as_of": "2026-12-06",
 "books": {"titles": 10000, "copies": 10000, "available_copies": 9992},
 "members": {"total": 6, "active": 5, "suspended": 1},
 "loans": {"all": 10, "active": 8, "on_loan": 4, "due_soon": 2, "overdue": 2, "returned": 2}}
```

| Your card | Field |
|---|---|
| Books in catalog | `books.titles` |
| Registered members | `members.total` |
| Active loans | `loans.active` |
| Overdue loans | `loans.overdue` |

### Forms

| Form | Send | Do not send |
|---|---|---|
| Add book | `title`, `authors` (required); `isbn` (ISBN-10 or ISBN-13, hyphens or spaces allowed), `publication_year` (integer, -3000 to this year, not 0) | `copies`, `source`, or anything else (422) |
| Edit book | Only the fields in the book's `editable_fields`. `isbn: null` removes the ISBN; `publication_year: null` means unknown. | An empty body (422) |
| Add member | `first_name`, `last_name`, `email` (required); `phone` | `status` (new members are always `active`) |
| Edit member | Any of `first_name`, `last_name`, `email`, `phone` (`null` or `""` removes it), `status` | An empty body |
| Checkout | `book_id`, `member_id` only | **Any date** (422). Show the due date as read-only text: today + 14 days. |

- **Field names:** use the same names as the JSON fields for form `name` attributes, so validation errors (below) map straight onto fields.
- **Choosing a book at checkout:** with 10,000 books, use a search box backed by `GET /api/books?q=...&available=true&page_size=10` rather than a full `<select>`.
- **Choosing a member:** use `GET /api/members?q=...&status=active`.

## 4. Conventions

**Pagination.**
- Request: `page` (from 1) and `page_size` (default 25, maximum 100).
- Response: `{"items": [...], "page", "page_size", "total", "total_pages"}`.
- A page past the end returns `items: []` with the real totals.

**Sorting.** `sort` and `order` (`asc` or `desc`). The primary key always breaks ties, so the order is stable.

| List | `sort` values (default first) |
|---|---|
| Books | `title`, `authors`, `publication_year`, `book_id` |
| Members | `last_name`, `first_name`, `email`, `member_since`, `member_id` |
| Loans | `due_on`, `checked_out_on`, `returned_on`, `loan_id` |

**Search** (`q`, up to 200 characters).
- Every word must match some field, ignoring case.
- **Books:** title, authors, year, and ISBN (hyphens or spaces are fine).
- **Members:** names and email.
- **Loans:** book title, authors, and the member's names and email.
- Accents are not folded: "Bronte" does not find "Brontë".

**Dates.** `YYYY-MM-DD`. "Today" is the server's date in America/Chicago, returned as `as_of` on the loans list, members list, dashboard, and health check. Use `as_of` rather than the browser's clock when you need "today".

## 5. Errors

Every error has one shape:

```json
{"error": {"code": "loan_limit_reached", "message": "Member 1 already has 5 unreturned loans, the maximum.", "details": []}}
```

- **Show `error.message`** to the user. It is written in plain words.
- **For 422**, `error.details` is a list of `{"location": "body" | "query" | "path", "field": "<field name>", "message": "..."}`. Put each message beside the form field named `field`. Keep the form open, with what the user typed.

| Status | Codes | Suggested handling |
|---|---|---|
| 404 | `not_found` | "No longer exists"; refresh the list |
| 409 | `isbn_taken`, `email_taken` | Message beside the ISBN or email field |
| 409 | `imported_book_locked`, `book_identity_locked`, `book_has_loan_history` | Should not happen if Edit/Delete follow `editable_fields` and `deletable`; show the message |
| 409 | `member_has_loan_history` | Offer "Suspend instead" (`PATCH` with `status: "suspended"`) |
| 409 | `member_not_active`, `loan_limit_reached`, `already_borrowing_book`, `no_copy_available` | Show the message on the checkout form |
| 409 | `loan_already_returned` | Refresh the loan |
| 422 | `validation_error` | Field messages from `details` |
| 500 | `internal_error` | Generic failure message |
| 503 | `database_unavailable` | "Cannot reach the server; try again". The API recovers by itself. |

**When the backend is not running at all,** `fetch` rejects with a network error. Treat it like 503.

## 6. Rules the interface should reflect

**Books**
- **Imported books** (`source: "csv"`): no Edit and no Delete (`editable_fields: []`, `deletable: false`).
- **Books you add:** fully editable and deletable until first lent. After any loan, only `publication_year` can change, and the book cannot be deleted. This keeps past loans reading correctly.

**Members**
- Statuses are `active` and `suspended`. Suspended members cannot borrow but can return.
- A member who has ever borrowed cannot be removed (`deletable: false`); suspend instead.

**Loans**
- **Due date:** 14 days, set by the server.
- **Limit:** at most 5 unreturned loans per member, overdue included.
- **Same book:** a member cannot hold two copies of the same book at once.
- **Return:** each loan can be returned once.
- No late fees.
- Concurrent checkouts are safe: two people can never get the same copy.

**Statuses (computed by the backend):**

| Status | Condition |
|---|---|
| `returned` | returned |
| `overdue` | due date before today |
| `due_soon` | due today through 3 days from today, inclusive |
| `on_loan` | otherwise |

## 7. Your findings

| Finding | Resolution |
|---|---|
| **B4** Years before year 1 | `publication_year` is an integer; negative means BCE (31 books; earliest -1750, The Epic of Gilgamesh). `null` means unknown (21 books). Display "1750 BCE"; the edit form sends the integer. |
| **B5** Search limits | Server-side: words across fields combine, hyphenated ISBNs match, years match. Dates are not searchable; sort loans by date instead. |
| **B6** Tab counts ignore search | `counts` honors `q` (and `member_id`, `book_id`). |
| **B8** Past due dates | The checkout request has no date fields; the server sets due = today + 14. Make the due date read-only. |

## 8. Answers to your outstanding questions

From `BACKEND_INTEGRATION_PROCEDURE.md` phase 0, and `INTEGRATION_TESTING_CHECKLIST.md` section 3.

| Question | Answer |
|---|---|
| Which GitHub username owns the backend, and which should be invited to the frontend? | `AshaAbdulkadir` for both |
| Which branch? | `main` |
| Anything needed besides Docker Desktop? | No. No `.env`, no setup step, no download. |
| Is `books.csv` loaded automatically, and how long does it take? | Yes, on first start. The load itself takes about 1 second. On the Mac, with base images already downloaded, startup to healthy took about 11 seconds. |
| Does the backend allow `http://localhost:5173`? | Yes (also `:4173` for `vite preview`). No proxy needed. |
| Sample members and loans? Reset? | 6 fictional members and 10 loans covering every status, dated from the database's first start (so statuses move as days pass). Reset: `docker compose down -v` then `docker compose up`. **This deletes all data**, including anything added through the app. There is no reset endpoint. |
| Is the API finished? Will endpoints change before December 9? | Finished and merged into `main`. No further changes are planned; if one becomes necessary, Asha will tell you before it is merged. |
| Login or key? | None |
| Paging and search? | Both on the server (section 4). |
| Total count given? | Yes: `total` and `total_pages` |
| Which dataset columns come back, and how are missing values returned? | List: the fields in section 3. Detail `raw`: all supplier fields as stored. Missing values are JSON `null`. |
| Which operations exist? | All 13 in your inventory, plus details and ingestion runs (section 3) |
| Date format and time zone? | `YYYY-MM-DD` calendar dates; "today" is America/Chicago, returned as `as_of` |
| How is loan status decided? | By the backend, from the dates (section 6). Do not compute it in the browser. |
| How is availability decided? | By the backend: copies minus unreturned loans (`available_copies`, `total_copies`) |
| What does an error look like? | Section 5 |
| Required fields and rules? | Section 3 (Forms) and `docs/BUSINESS_RULES.md`; also in the OpenAPI schemas |
| Deleting a book or member that has loans? | 409 (`book_has_loan_history`, `member_has_loan_history`); use `deletable` to hide the button |
| Checking out a book with no copies available? | 409 `no_copy_available`. Use `available=true` when searching for books to lend. |
| Which ISBN forms are accepted and returned? | Accepted: ISBN-10 or ISBN-13, with or without hyphens or spaces; final `x` allowed. Returned: cleaned `isbn_10` and `isbn_13` (digits, possibly final `X`), either possibly `null`. |

## 9. Differences from the originally proposed contract

All are additive except the member status name.

| Difference | Impact |
|---|---|
| Member status `suspended` (your placeholder said `inactive`) | Rename the label and filter value |
| Book and member details include `has_loan_history` | Optional to use |
| New code `book_identity_locked` | Shown only if Edit ignores `editable_fields` |
| Dashboard `loans` includes `all` and uses the same shape as the loans list's `counts` | Optional |
| Members list includes `as_of` | Optional |
| `raw` is `null` for manual books | Read `raw` only for imported books |
| `q` is limited to 200 characters | None in practice |
| `GET /api/ingestion/runs` exists | Optional |
| Every operation documents 500 and 503 | None |

## 10. Known limitations

- **Windows:** not yet run on Windows. Your confirmation is the remaining check. *Update, 2026-12-06: confirmed by George; 223 of 223 tests pass on Windows 11. No longer a limitation.*
- **Accents:** search is accent-sensitive.
- **CORS rejection format:** a CORS preflight from a non-approved origin gets a plain-text 400 from the CORS layer, not the JSON error format. You will not see this from the approved origins.
- **Demo data drifts:** the demonstration loans are dated from the database's first start, so their statuses change day by day. By the December 10 presentation they will have moved.
- **Data reset:** there is no API endpoint to reset data. Only `docker compose down -v`, which deletes everything.

## 11. Integration checklist

- [ ] Docker Desktop with WSL 2 installed; `docker run --rm hello-world` works
- [ ] Backend cloned into the sister folder; `docker compose up --build` succeeds on Windows
- [ ] `http://localhost:8000/api/health` shows `"books":10000`
- [ ] `http://localhost:8000/docs` opens; `openapi.json` saved with the backend commit
- [ ] `.env.example` with `VITE_API_BASE_URL=http://localhost:8000`
- [ ] One GET from `http://localhost:5173` succeeds with no CORS error in the console
- [ ] Books list: server-side paging and search; BCE and unknown years displayed
- [ ] Members list and Loans list with the real field names; tab counts from `counts`
- [ ] Dashboard cards from `GET /api/dashboard`
- [ ] Add, edit, and delete book, honoring `editable_fields` and `deletable`
- [ ] Add, edit, suspend, and remove member, honoring `deletable`
- [ ] Checkout (no date fields; read-only due date) and return
- [ ] 422 `details` shown beside fields; 409 `message` shown; 503 and network errors show "cannot reach the server"
- [ ] Report anything in the Windows steps that does not work as written
