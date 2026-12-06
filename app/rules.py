"""Module 6 business rule constants (docs/BUSINESS_RULES.md). One place, used everywhere."""

LOAN_PERIOD_DAYS = 14        # BR-10: due date = checkout date + 14 days (D5)
DUE_SOON_DAYS = 3            # BR-13: due today through today + 3 is "due soon" (D5)
MAX_ACTIVE_LOANS = 5         # BR-11: unreturned loans per member, overdue included (D5, A4)

MIN_MANUAL_YEAR = -3000      # BR-04: manual publication year range (A8); 0 is not a year
TITLE_MAX = 500              # BR-02
AUTHORS_MAX = 1000           # BR-02
NAME_MAX = 100               # BR-06
EMAIL_MAX = 254              # BR-06
PHONE_MAX = 40               # BR-06

DB_INT_MAX = 2147483647      # largest PostgreSQL integer, for identifier validation
