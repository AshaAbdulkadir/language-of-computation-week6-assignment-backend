"""T16: dashboard statistics reconcile with independent SQL and follow real changes."""

from datetime import timedelta


def independent_stats(sql, today):
    """Recompute everything from raw rows in Python, without the API's SQL."""
    loans = sql.execute("SELECT copy_id, due_on, returned_on FROM loans").fetchall()
    open_copies = {copy for copy, _, returned in loans if returned is None}
    status = {"on_loan": 0, "due_soon": 0, "overdue": 0, "returned": 0}
    for _, due, returned in loans:
        if returned is not None:
            status["returned"] += 1
        elif due < today:
            status["overdue"] += 1
        elif due <= today + timedelta(days=3):
            status["due_soon"] += 1
        else:
            status["on_loan"] += 1
    copies = [row[0] for row in sql.execute("SELECT copy_id FROM book_copies")]
    members = [row[0] for row in sql.execute("SELECT status FROM members")]
    return {
        "books": {"titles": sql.execute("SELECT count(*) FROM books").fetchone()[0], "copies": len(copies),
                  "available_copies": sum(1 for c in copies if c not in open_copies)},
        "members": {"total": len(members), "active": members.count("active"), "suspended": members.count("suspended")},
        "loans": {"all": len(loans), "active": len(loans) - status["returned"], **status},
    }


def without_date(body):
    return {k: v for k, v in body.items() if k != "as_of"}


def test_dashboard_matches_independent_sql(ro_api, ro_sql, seed_date):
    body = ro_api.get("/api/dashboard").json()
    assert body["as_of"] == seed_date.isoformat()
    assert without_date(body) == independent_stats(ro_sql, seed_date)
    assert body["books"] == {"titles": 10000, "copies": 10000, "available_copies": 9992}
    assert body["members"] == {"total": 6, "active": 5, "suspended": 1}
    assert body["loans"] == {"all": 10, "active": 8, "on_loan": 4, "due_soon": 2, "overdue": 2, "returned": 2}


def test_dashboard_agrees_with_the_list_endpoints(ro_api):
    dash = ro_api.get("/api/dashboard").json()
    assert dash["loans"] == ro_api.get("/api/loans").json()["counts"]
    assert dash["books"]["titles"] == ro_api.get("/api/books").json()["total"]
    assert dash["members"]["total"] == ro_api.get("/api/members").json()["total"]
    assert dash["members"]["suspended"] == ro_api.get("/api/members?status=suspended").json()["total"]


def test_dashboard_follows_checkout_and_return(api, sql, seed_date):
    start = api.get("/api/dashboard").json()
    loan = api.post("/api/loans", json={"book_id": 42, "member_id": 6}).json()
    after_checkout = api.get("/api/dashboard").json()
    api.post("/api/loans/{}/return".format(loan["loan_id"]))
    after_return = api.get("/api/dashboard").json()

    assert after_checkout["books"]["available_copies"] == start["books"]["available_copies"] - 1
    assert after_checkout["loans"]["active"] == start["loans"]["active"] + 1
    assert after_checkout["loans"]["on_loan"] == start["loans"]["on_loan"] + 1
    assert after_return["books"]["available_copies"] == start["books"]["available_copies"]
    assert after_return["loans"]["active"] == start["loans"]["active"]
    assert after_return["loans"]["returned"] == start["loans"]["returned"] + 1
    assert without_date(after_return) == independent_stats(sql, seed_date)


def test_dashboard_follows_the_date(api, sql, seed_date):
    later = seed_date + timedelta(days=5)
    api.app.state.today = lambda: later
    assert without_date(api.get("/api/dashboard").json()) == independent_stats(sql, later)


def test_ingestion_runs_endpoint(ro_api):
    runs = ro_api.get("/api/ingestion/runs").json()
    assert len(runs) == 1
    run = runs[0]
    assert (run["file_name"], run["status"], run["rows_read"], run["loaded"], run["warnings"], run["review"]) == (
        "books.csv", "completed", 10000, 10000, 763, 11)
