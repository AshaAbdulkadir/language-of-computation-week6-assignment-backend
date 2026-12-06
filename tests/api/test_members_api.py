"""T12, T17: members listing, search, detail, registration, edits, and removal.

Seeded members (ids in insertion order): 1 Avery Brooks (5 unreturned, 1 overdue),
2 Bianca Okoro (1 unreturned and overdue, 1 returned), 3 Caleb Nguyen (1),
4 Dana Whitfield (suspended, 1 returned), 5 Elias Moreno (1), 6 Farah Haddad (none).
"""

from tests.api.helpers import assert_error


def test_list_sorted_by_last_name_with_loan_counts(ro_api, seed_date):
    body = ro_api.get("/api/members").json()
    assert body["total"] == 6 and body["as_of"] == seed_date.isoformat()
    assert [m["last_name"] for m in body["items"]] == ["Brooks", "Haddad", "Moreno", "Nguyen", "Okoro", "Whitfield"]
    counts = {m["member_id"]: (m["active_loans"], m["overdue_loans"], m["status"]) for m in body["items"]}
    assert counts == {1: (5, 1, "active"), 2: (1, 1, "active"), 3: (1, 0, "active"),
                      4: (0, 0, "suspended"), 5: (1, 0, "active"), 6: (0, 0, "active")}
    assert body["items"][0]["full_name"] == "Avery Brooks"


def test_search_filter_sort_and_paging(ro_api):
    assert [m["member_id"] for m in ro_api.get("/api/members?q=OKORO").json()["items"]] == [2]
    assert [m["member_id"] for m in ro_api.get("/api/members?q=example.edu brooks").json()["items"]] == [1]
    assert [m["member_id"] for m in ro_api.get("/api/members?status=suspended").json()["items"]] == [4]
    assert [m["member_id"] for m in ro_api.get("/api/members?sort=member_since&order=desc&page_size=2").json()["items"]] == [6, 5]
    page2 = ro_api.get("/api/members?page=2&page_size=4").json()
    assert (len(page2["items"]), page2["total_pages"]) == (2, 2)
    for query in ("status=inactive", "sort=age", "page_size=0"):
        assert_error(ro_api.get("/api/members?" + query), 422, "validation_error")


def test_detail_and_deletable(ro_api):
    assert ro_api.get("/api/members/6").json()["deletable"] is True
    avery = ro_api.get("/api/members/1").json()
    assert (avery["has_loan_history"], avery["deletable"]) == (True, False)
    assert_error(ro_api.get("/api/members/999"), 404, "not_found")
    assert_error(ro_api.get("/api/members/0"), 422, "validation_error")


def test_register_member(api, seed_date):
    r = api.post("/api/members", json={"first_name": " Test ", "last_name": "Person",
                                        "email": "  Test.Person@Example.EDU ", "phone": "615-555-0100"})
    assert r.status_code == 201
    m = r.json()
    assert r.headers["location"] == "/api/members/{}".format(m["member_id"])
    assert (m["first_name"], m["email"], m["status"], m["member_since"]) == (
        "Test", "test.person@example.edu", "active", seed_date.isoformat())
    assert (m["active_loans"], m["overdue_loans"], m["deletable"]) == (0, 0, True)


def test_email_must_be_unique_ignoring_case(api):
    assert_error(api.post("/api/members", json={"first_name": "A", "last_name": "B",
                                                 "email": "AVERY.BROOKS@Example.edu"}), 409, "email_taken")


def test_registration_validation(api):
    cases = [
        ({"first_name": "A", "last_name": "B", "email": "not-an-email"}, "email"),
        ({"first_name": "A", "email": "a@example.edu"}, "last_name"),
        ({"first_name": "", "last_name": "B", "email": "a@example.edu"}, "first_name"),
        ({"first_name": "A" * 101, "last_name": "B", "email": "a@example.edu"}, "first_name"),
        ({"first_name": "A", "last_name": "B", "email": "a@example.edu", "status": "suspended"}, "status"),
    ]
    for payload, field in cases:
        body = assert_error(api.post("/api/members", json=payload), 422, "validation_error")
        assert field in [d["field"] for d in body["error"]["details"]], payload


def test_edit_member(api):
    r = api.patch("/api/members/6", json={"status": "suspended", "phone": "", "last_name": "Haddad-Smith"})
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["phone"], r.json()["last_name"]) == ("suspended", None, "Haddad-Smith")
    assert api.patch("/api/members/6", json={"email": "FARAH.HADDAD@example.edu"}).status_code == 200   # own email
    assert_error(api.patch("/api/members/6", json={"email": "avery.brooks@example.edu"}), 409, "email_taken")
    for payload in ({}, {"first_name": None}, {"status": "inactive"}, {"email": "x"}, {"member_since": "2020-01-01"}):
        assert_error(api.patch("/api/members/6", json=payload), 422, "validation_error")
    assert_error(api.patch("/api/members/999", json={"status": "active"}), 404, "not_found")


def test_remove_member(api):
    assert api.delete("/api/members/6").status_code == 204
    assert_error(api.get("/api/members/6"), 404, "not_found")
    assert_error(api.delete("/api/members/1"), 409, "member_has_loan_history")
    assert_error(api.delete("/api/members/4"), 409, "member_has_loan_history")   # only returned loans: still history
    assert_error(api.delete("/api/members/999"), 404, "not_found")
