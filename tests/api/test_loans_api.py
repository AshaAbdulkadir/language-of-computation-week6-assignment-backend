"""T13, T14, T16, B6, B8: loans listing, status boundaries, checkout, and return.

Seeded loans relative to the seed date T (loan ids in order):
 1 Avery book 1 due T (due_soon)      2 Avery book 2 due T+3 (due_soon)
 3 Avery book 3 due T-1 (overdue)     4 Avery book 4 due T+12 (on_loan)
 5 Avery book 5 due T+10 (on_loan)    6 Bianca book 6 due T-10 (overdue)
 7 Bianca book 7 returned early       8 Caleb book 8 due T+4 (on_loan)
 9 Dana book 9 returned late          10 Elias book 10 due T+7 (on_loan)
"""

from datetime import timedelta

from tests.api.helpers import assert_error

SEEDED_COUNTS = {"all": 10, "active": 8, "on_loan": 4, "due_soon": 2, "overdue": 2, "returned": 2}


def statuses(api, **params):
    body = api.get("/api/loans", params={"page_size": 100, **params}).json()
    return {loan["loan_id"]: loan["status"] for loan in body["items"]}


# ---------------------------------------------------------------- listing and counts

def test_list_with_complete_counts(ro_api, seed_date):
    body = ro_api.get("/api/loans").json()
    assert body["counts"] == SEEDED_COUNTS
    assert (body["total"], body["as_of"]) == (10, seed_date.isoformat())
    due = [loan["due_on"] for loan in body["items"]]
    assert due == sorted(due)
    first = body["items"][0]
    assert set(first) == {"loan_id", "status", "checked_out_on", "due_on", "returned_on", "days_overdue",
                          "copy_id", "book", "member"}


def test_each_status_filter_agrees_with_its_count(ro_api):
    for status in ("all", "active", "on_loan", "due_soon", "overdue", "returned"):
        body = ro_api.get("/api/loans", params={"status": status, "page_size": 100}).json()
        assert body["total"] == SEEDED_COUNTS[status] == len(body["items"]), status
        if status not in ("all", "active"):
            assert {loan["status"] for loan in body["items"]} == {status}
        if status == "active":
            assert "returned" not in {loan["status"] for loan in body["items"]}


def test_counts_ignore_status_and_page_but_follow_search(ro_api):
    # B6: tab counts are complete whatever tab or page is shown...
    paged = ro_api.get("/api/loans?status=returned&page=3&page_size=1").json()
    assert paged["counts"] == SEEDED_COUNTS and paged["items"] == []
    # ...and they honor the search text.
    avery = ro_api.get("/api/loans?q=avery").json()
    assert avery["counts"] == {"all": 5, "active": 5, "on_loan": 2, "due_soon": 2, "overdue": 1, "returned": 0}
    by_title = ro_api.get("/api/loans?q=hunger").json()
    assert [loan["loan_id"] for loan in by_title["items"]] == [1] and by_title["counts"]["all"] == 1


def test_member_and_book_filters(ro_api):
    assert sorted(statuses(ro_api, member_id=2)) == [6, 7]
    assert list(statuses(ro_api, book_id=8)) == [8]
    assert_error(ro_api.get("/api/loans?status=late"), 422, "validation_error")
    assert_error(ro_api.get("/api/loans/999"), 404, "not_found")


# ---------------------------------------------------------------- status boundaries (T14)

def test_status_boundaries_on_the_seed_date(ro_api):
    s = statuses(ro_api)
    assert s[1] == "due_soon"      # due today: due soon, not overdue
    assert s[2] == "due_soon"      # due today + 3: still due soon
    assert s[8] == "on_loan"       # due today + 4: on loan
    assert s[3] == "overdue"       # due yesterday: overdue
    assert s[9] == "returned"      # returned late: returned, not overdue
    loans = {loan["loan_id"]: loan for loan in ro_api.get("/api/loans?page_size=100").json()["items"]}
    assert (loans[3]["days_overdue"], loans[6]["days_overdue"], loans[1]["days_overdue"], loans[9]["days_overdue"]) == (1, 10, 0, 0)


def test_statuses_move_with_the_date(api, seed_date):
    api.app.state.today = lambda: seed_date + timedelta(days=1)
    s = statuses(api)
    assert s[1] == "overdue"       # was due yesterday now
    assert s[8] == "due_soon"      # due in exactly 3 days now
    assert api.get("/api/loans/1").json()["days_overdue"] == 1


# ---------------------------------------------------------------- checkout (T13, B8)

def test_checkout_sets_server_dates_and_updates_inventory(api, seed_date):
    before_book = api.get("/api/books/500").json()
    before_dash = api.get("/api/dashboard").json()
    r = api.post("/api/loans", json={"book_id": 500, "member_id": 6})
    assert r.status_code == 201
    loan = r.json()
    assert r.headers["location"] == "/api/loans/{}".format(loan["loan_id"])
    assert (loan["checked_out_on"], loan["due_on"], loan["status"], loan["returned_on"]) == (
        seed_date.isoformat(), (seed_date + timedelta(days=14)).isoformat(), "on_loan", None)
    assert (loan["book"]["book_id"], loan["member"]["member_id"]) == (500, 6)
    after_book = api.get("/api/books/500").json()
    after_dash = api.get("/api/dashboard").json()
    assert (before_book["available_copies"], after_book["available_copies"]) == (1, 0)
    assert after_dash["books"]["available_copies"] == before_dash["books"]["available_copies"] - 1
    assert after_dash["loans"]["active"] == before_dash["loans"]["active"] + 1
    assert api.get("/api/members/6").json()["active_loans"] == 1


def test_client_cannot_choose_dates(api):
    for extra in ({"due_on": "2030-01-01"}, {"checked_out_on": "2020-01-01"}, {"copy_id": 1}):
        body = assert_error(api.post("/api/loans", json={"book_id": 500, "member_id": 6, **extra}),
                            422, "validation_error")
        assert list(extra)[0] in [d["field"] for d in body["error"]["details"]]


def test_checkout_validation(api):
    for payload in ({"book_id": 500}, {"member_id": 6}, {"book_id": "500", "member_id": 6},
                    {"book_id": 0, "member_id": 6}, {"book_id": 1.5, "member_id": 6}):
        assert_error(api.post("/api/loans", json=payload), 422, "validation_error")
    assert_error(api.post("/api/loans", json={"book_id": 999999, "member_id": 6}), 404, "not_found")
    assert_error(api.post("/api/loans", json={"book_id": 500, "member_id": 999}), 404, "not_found")


def test_suspended_member_cannot_borrow(api):
    assert_error(api.post("/api/loans", json={"book_id": 500, "member_id": 4}), 409, "member_not_active")


def test_five_loan_limit_counts_overdue_loans(api):
    # Avery has 5 unreturned loans, one of them overdue.
    assert_error(api.post("/api/loans", json={"book_id": 500, "member_id": 1}), 409, "loan_limit_reached")
    api.post("/api/loans/3/return")       # return the overdue one
    assert api.post("/api/loans", json={"book_id": 500, "member_id": 1}).status_code == 201
    assert_error(api.post("/api/loans", json={"book_id": 501, "member_id": 1}), 409, "loan_limit_reached")


def test_no_available_copy(api):
    assert_error(api.post("/api/loans", json={"book_id": 1, "member_id": 6}), 409, "no_copy_available")


def test_cannot_borrow_two_copies_of_one_book(api, sql):
    sql.execute("INSERT INTO book_copies (book_id, acquired_on) VALUES (6, current_date)")   # book 6 now has a free copy
    assert_error(api.post("/api/loans", json={"book_id": 6, "member_id": 2}), 409, "already_borrowing_book")
    assert api.post("/api/loans", json={"book_id": 6, "member_id": 6}).status_code == 201   # someone else can


# ---------------------------------------------------------------- return

def test_return_then_duplicate_return(api, sql, seed_date):
    r = api.post("/api/loans/1/return")
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["returned_on"]) == ("returned", seed_date.isoformat())
    assert_error(api.post("/api/loans/1/return"), 409, "loan_already_returned")
    assert_error(api.post("/api/loans/999/return"), 404, "not_found")
    assert api.get("/api/books/1").json()["available_copies"] == 1
    assert sql.execute("SELECT count(*) FROM loans").fetchone()[0] == 10          # kept, never deleted


def test_suspended_member_can_return(api):
    assert api.patch("/api/members/2", json={"status": "suspended"}).status_code == 200
    assert api.post("/api/loans/6/return").json()["status"] == "returned"
    assert api.get("/api/loans/6").json()["days_overdue"] == 0


def test_returned_copy_can_be_borrowed_again(api):
    api.post("/api/loans/1/return")
    assert api.post("/api/loans", json={"book_id": 1, "member_id": 6}).status_code == 201
