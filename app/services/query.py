"""Search, sorting, and pagination helpers shared by the list endpoints (D9, B5).

Search rules (BR-18): the text is split on whitespace and every word must
match at least one searchable field, case-insensitively, as a substring.
LIKE wildcards typed by the user (%, _) and backslashes are escaped, so they
match literally. Only allow-listed column expressions are ever placed in SQL
text; every value is a bound parameter.
"""

import re

YEAR_TOKEN = re.compile(r"-?[0-9]{1,4}")
ISBN_SHAPE = re.compile(r"[0-9]{9}[0-9X]|[0-9]{13}")


def like_pattern(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return "%" + escaped + "%"


def search_words(q):
    return q.split() if q else []


def isbn_candidate(text):
    """The text as a cleaned ISBN if, after removing spaces and hyphens, it has an ISBN's shape."""
    if not text:
        return None
    s = re.sub(r"[\s\-]", "", text).upper()
    return s if ISBN_SHAPE.fullmatch(s) else None


def word_conditions(q, text_columns, params, prefix, year_column=None, isbn_columns=()):
    """SQL conditions (joined with AND) requiring every word of q to match."""
    clauses = []
    for i, word in enumerate(search_words(q)):
        key = "{}w{}".format(prefix, i)
        params[key] = like_pattern(word)
        alternatives = ["{} ILIKE %({})s".format(col, key) for col in text_columns]
        if year_column and YEAR_TOKEN.fullmatch(word):
            ykey = "{}y{}".format(prefix, i)
            params[ykey] = int(word)
            alternatives.append("{} = %({})s".format(year_column, ykey))
        isbn = isbn_candidate(word) if isbn_columns else None
        if isbn:
            ikey = "{}i{}".format(prefix, i)
            params[ikey] = isbn
            alternatives += ["{} = %({})s".format(col, ikey) for col in isbn_columns]
        clauses.append("(" + " OR ".join(alternatives) + ")")
    return clauses


def order_by(sort_options, sort, order):
    """ORDER BY text from an allow-listed template; the primary key always breaks ties."""
    direction = "DESC" if order == "desc" else "ASC"
    return sort_options[sort].format(d=direction)


def page_window(page, page_size, params):
    params["limit"] = page_size
    params["offset"] = (page - 1) * page_size


def page_envelope(items, page, page_size, total):
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
    }
