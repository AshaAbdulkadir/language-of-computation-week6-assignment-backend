"""Synthetic demonstration members and loans (D7).

All people are fictional and use example.edu addresses (A10). Loan dates are
relative to the day the database is first initialized (A9), and every loan
follows the 14-day rule (BR-10), so the seeded data covers each loan status
and both due-soon boundaries on that day:

    due today              -> due_soon (boundary)
    due today + 3          -> due_soon (boundary)
    due today + 4          -> on_loan  (boundary)
    due yesterday          -> overdue  (boundary)
    returned on time / late
    one member at the 5-loan maximum, one suspended member, one member with no loans

Seeding runs once, inside the initialization transaction (BR-17).
"""

from datetime import timedelta

from app.rules import LOAN_PERIOD_DAYS

# first name, last name, email, status, member_since offset in days from the seed date
MEMBERS = [
    ("Avery", "Brooks", "avery.brooks@example.edu", "active", -400),
    ("Bianca", "Okoro", "bianca.okoro@example.edu", "active", -250),
    ("Caleb", "Nguyen", "caleb.nguyen@example.edu", "active", -180),
    ("Dana", "Whitfield", "dana.whitfield@example.edu", "suspended", -300),
    ("Elias", "Moreno", "elias.moreno@example.edu", "active", -90),
    ("Farah", "Haddad", "farah.haddad@example.edu", "active", -5),
]

# member index, imported book_id, checkout offset, return offset (None = unreturned)
LOANS = [
    (0, 1, -14, None),   # due today: due_soon boundary
    (0, 2, -11, None),   # due today + 3: due_soon boundary
    (0, 3, -15, None),   # due yesterday: overdue boundary
    (0, 4, -2, None),    # due today + 12: on_loan
    (0, 5, -4, None),    # due today + 10: on_loan (Avery now holds 5, the maximum)
    (1, 6, -24, None),   # due today - 10: overdue
    (1, 7, -30, -20),    # returned 4 days early
    (2, 8, -10, None),   # due today + 4: on_loan boundary
    (3, 9, -40, -21),    # returned 5 days late; member later suspended
    (4, 10, -7, None),   # due today + 7: on_loan
]


def seed_demo_data(conn, seed_date):
    member_ids = []
    for first, last, email, status, since_offset in MEMBERS:
        row = conn.execute(
            """
            INSERT INTO members (first_name, last_name, email, status, member_since)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING member_id
            """,
            (first, last, email, status, seed_date + timedelta(days=since_offset)),
        ).fetchone()
        member_ids.append(row[0])

    for member_index, book_id, checkout_offset, return_offset in LOANS:
        copy = conn.execute(
            "SELECT copy_id FROM book_copies WHERE book_id = %s ORDER BY copy_id LIMIT 1", (book_id,)
        ).fetchone()
        if copy is None:
            raise RuntimeError("Seed data needs a copy of book {}, but none exists".format(book_id))
        checked_out_on = seed_date + timedelta(days=checkout_offset)
        returned_on = None if return_offset is None else seed_date + timedelta(days=return_offset)
        conn.execute(
            """
            INSERT INTO loans (copy_id, member_id, checked_out_on, due_on, returned_on)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (copy[0], member_ids[member_index], checked_out_on,
             checked_out_on + timedelta(days=LOAN_PERIOD_DAYS), returned_on),
        )
    return {"members": len(MEMBERS), "loans": len(LOANS)}
