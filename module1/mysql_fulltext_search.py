# mysql_fulltext_search.py

from mysql_utils import get_mysql_connection


def search_fulltext_natural(query: str, limit: int = 10):
    """
    MySQL FULLTEXT search on (name, crimes) using NATURAL LANGUAGE MODE.
    Returns list of rows with a 'score' field.
    """
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT
            uid,
            name,
            nationality,
            date_of_birth,
            crimes,
            MATCH(name, crimes) AGAINST(%s IN NATURAL LANGUAGE MODE) AS score
        FROM criminal_person_raw
        WHERE MATCH(name, crimes) AGAINST(%s IN NATURAL LANGUAGE MODE)
        ORDER BY score DESC
        LIMIT %s
    """

    cursor.execute(sql, (query, query, limit))
    rows = cursor.fetchall()

    cursor.close()
    conn.close()
    return rows

def search_fulltext_boolean(query: str, limit: int = 10):
    """
    MySQL FULLTEXT search using BOOLEAN MODE.
    'query' can contain +word -word, etc.
    """
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT
            uid,
            name,
            nationality,
            date_of_birth,
            crimes
        FROM criminal_person_raw
        WHERE MATCH(name, crimes) AGAINST(%s IN BOOLEAN MODE)
        LIMIT %s
    """

    cursor.execute(sql, (query, limit))
    rows = cursor.fetchall()

    cursor.close()
    conn.close()
    return rows

def interactive_fulltext_search():
    """
    Simple CLI wrapper to let user choose natural/boolean mode and print results.
    """
    print("\n=== MySQL FULLTEXT search on criminals (name + crimes) ===")
    q = input("Enter search text (e.g. 'gun pistol firearm'): ").strip()
    if not q:
        print("No query entered.\n")
        return

    mode = input("Choose mode: (n)atural [default] or (b)oolean: ").strip().lower()
    if mode not in ("n", "b", ""):
        print("Unknown mode, defaulting to natural.\n")
        mode = "n"

    if mode in ("", "n"):
        rows = search_fulltext_natural(q, limit=10)
        print(f"\n[NATURAL LANGUAGE MODE] Results for: {q}\n")
    else:
        rows = search_fulltext_boolean(q, limit=10)
        print(f"\n[BOOLEAN MODE] Results for: {q}\n")

    if not rows:
        print("No matches found.\n")
        return

    for row in rows:
        print("-" * 60)
        if "score" in row:
            print(f"Score: {row['score']}")
        print(f"UID: {row.get('uid')}")
        print(f"Name: {row.get('name')}")
        print(f"Nationality: {row.get('nationality')}")
        print(f"Date of birth: {row.get('date_of_birth')}")
        print(f"Crimes: {row.get('crimes')}")
    print()
