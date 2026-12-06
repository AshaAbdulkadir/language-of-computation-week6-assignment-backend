# Business Rules (Module 6)

**Status:** implemented, tested, and validated end to end, 2026-12-06. Constants live in `app/rules.py`.

**Today** means the current calendar date in `America/Chicago` (`APP_TIMEZONE`, decision A6), computed by the server.

## Books and ISBNs

**BR-01. Imported books.** Loaded only by the unchanged Module 4 engine under `module4/rules.md` v1.1, from the original 10,000-row `books.csv` (D4). The API never changes their supplier data.

**BR-02. Manual books.** `title` (1 to 500 characters) and `authors` (1 to 1000 characters) are required after trimming. A manual book gets an ID from 1,000,000 upward and **one physical copy** (acquired today).

**BR-03. Manual ISBNs.** Optional. Spaces and hyphens are removed and a final `x` is uppercased. The value must then be a valid ISBN-10 (R10) or a valid `978`/`979` ISBN-13 not starting `9790` (R11), checked with the Module 4 functions. The other form is derived where one exists (R14; a `979` ISBN has no ISBN-10). No ingestion repairs (padding, scientific notation, `.0`) apply: an invalid value is rejected with 422 (A7). A cleaned ISBN already used by another book in either form is refused with 409 `isbn_taken`.

**BR-04. Publication year.** Optional for manual books; when given, an integer from -3000 to the current year, never 0 (A8). Negative means BCE. Imported years are derived from the supplier text (`"2008.0"` becomes 2008) and are never rejected; unparseable or blank text gives an unknown (`null`) year.

**BR-05. Editing and deleting books (A2, S2).**

| Book | May edit | May delete |
|---|---|---|
| Imported | nothing (409 `imported_book_locked`) | no (409 `imported_book_locked`) |
| Manual, never lent | title, authors, ISBN, publication year | yes; its copies go with it |
| Manual, with any loan history | publication year only (409 `book_identity_locked` for the rest) | no (409 `book_has_loan_history`) |

Loans read the book's title through the copy, so freezing identity once a book has been lent keeps every past loan reading as it did.

## Members

**BR-06. Registration.** First and last name 1 to 100 characters after trimming; email required, stored trimmed and lowercased, shaped like `name@domain.tld`; phone optional (an empty value means none). New members are `active`, and `member_since` is today. Only fictional data is used in this project.

**BR-07. Email uniqueness.** Unique ignoring case (409 `email_taken`), enforced by the API and by the database.

**BR-08. Status.** `active` or `suspended` (A3). A suspended member cannot borrow (409 `member_not_active`) but can return books. Changing status does not change existing loans.

## Loans

**BR-09. Checkout eligibility.** Checked in this order: the member exists (404), the book exists (404), the member is active (409 `member_not_active`), the member has fewer than 5 unreturned loans (409 `loan_limit_reached`), the member does not already hold an unreturned copy of the same book (409 `already_borrowing_book`, A5), and a copy is free (409 `no_copy_available`).

**BR-10. Dates.** `checked_out_on` is today and `due_on` is today + 14 days. The client cannot send either (422).

**BR-11. Maximum active loans.** 5 unreturned loans per member. Overdue loans count toward the limit and do not otherwise block borrowing (A4). There are no late fees (D5).

**BR-12. Availability.** A book's `available_copies` is its copies minus its unreturned loans, computed on every request (D17). A copy can have at most one unreturned loan; the database enforces this with a partial unique index.

**BR-13. Loan status.** Computed, never stored, in this order:

1. `returned` if `returned_on` is set;
2. `overdue` if `due_on` is before today;
3. `due_soon` if `due_on` is from today through today + 3, inclusive;
4. otherwise `on_loan`.

| Due date | Status |
|---|---|
| yesterday | overdue (`days_overdue` 1) |
| today | due_soon |
| today + 3 | due_soon |
| today + 4 | on_loan |

Counting the checkout day as day 0, a new loan is `on_loan` on days 0 to 10, `due_soon` on days 11 to 14 (day 14 is the due date), and `overdue` from day 15. `days_overdue` is today minus the due date for an unreturned overdue loan, otherwise 0.

**BR-14. Returning.** Sets `returned_on` to today. A loan can be returned once (409 `loan_already_returned`). Late returns are accepted without a fee. Suspended members can return.

**BR-15. Concurrency.** Checkout locks the member row first, then claims one free copy with `FOR UPDATE SKIP LOCKED`, then inserts the loan, all in one transaction. Simultaneous checkouts for one member are serialized, so the limit holds exactly; simultaneous checkouts of the last copy give it to exactly one request. The database's partial unique index is the final backstop.

## Deletion and history

**BR-16. Deletion restrictions.** A member can be removed only if they have never had a loan (409 `member_has_loan_history`; suspend them instead). Books follow BR-05. Loans are never deleted. The database enforces the same restrictions with `ON DELETE RESTRICT`.

**BR-17. Historical preservation.** Loan rows are permanent; returning only sets `returned_on`. Ingestion runs, warnings, and review records are kept unchanged in `ingestion_runs`.

## Initialization

**BR-18. Idempotent initialization.** On first start, in one all-or-nothing transaction: schema, ingestion of `books.csv`, one synthetic copy per imported book, and demonstration data; then a marker is recorded. Later starts change nothing, so user changes survive every restart. The Module 4 engine's own repeat safety (a second delivery of the same file is entirely skipped) is preserved and tested.

## Search and listing

**BR-19. Search.** Every word of `q` must match at least one searchable field, case-insensitively; wildcards are literal. Lists are paginated with a deterministic order, and their counts come from the same database snapshot as their items (S7).

## Ambiguities resolved during implementation

| Question | Resolution |
|---|---|
| Can a lent manual book still have its year corrected? | Yes. Only title, authors, and ISBN identify it (S2). |
| Does a member with only returned loans count as having history? | Yes. Any loan, returned or not, blocks removal. |
| Does suspending a member cancel their loans? | No. Loans continue and can be returned. |
| What does an empty `PATCH` body mean? | 422: send at least one field. |
