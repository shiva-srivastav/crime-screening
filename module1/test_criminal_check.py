import mysql.connector

# ---------- CONFIGURE THIS ----------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",  # <-- put your MySQL password
    "database": "fraud_screening",
}
# ------------------------------------


def connect_db():
    """Create and return a MySQL connection."""
    return mysql.connector.connect(**DB_CONFIG)


def check_criminal_by_uid(uid: str):
    """
    Check if a given FBI uid exists in criminal_person_raw.
    """
    conn = connect_db()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT id, uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
        WHERE uid = %s
        LIMIT 1
    """
    cursor.execute(sql, (uid,))
    row = cursor.fetchone()

    cursor.close()
    conn.close()

    if row:
        print("\n🚨 CRIMINAL FOUND BY UID 🚨")
        for k, v in row.items():
            print(f"  {k}: {v}")
    else:
        print("\n✅ No criminal found with that uid.")


def check_criminal_by_name(
    name: str,
    nationality: str | None = None,
    date_of_birth: str | None = None,
):
    """
    Simple example: search by exact name, with optional nationality and DOB filter.

    name          -> exact match on 'name' column
    nationality   -> optional exact match on 'nationality' column
    date_of_birth -> optional exact match on 'date_of_birth' (as stored in text)
    """
    conn = connect_db()
    cursor = conn.cursor(dictionary=True)

    conditions = ["name = %s"]
    params: list[str] = [name]

    if nationality:
        conditions.append("nationality = %s")
        params.append(nationality)

    if date_of_birth:
        # remember: date_of_birth is VARCHAR(100) in this raw table
        conditions.append("date_of_birth = %s")
        params.append(date_of_birth)

    where_clause = " AND ".join(conditions)

    sql = f"""
        SELECT id, uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
        WHERE {where_clause}
        LIMIT 10
    """

    cursor.execute(sql, tuple(params))
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    if rows:
        print(f"\n POSSIBLE CRIMINAL MATCHES ({len(rows)}) 🚨")
        for row in rows:
            print("-" * 40)
            for k, v in row.items():
                print(f"  {k}: {v}")
    else:
        print("\n No criminals found for that name/filters.")

def search_criminal_fulltext(query: str):
    """
    Use MySQL FULLTEXT index on (name, crimes) to find likely matches.
    'query' can be words like: "robbery bank", or boolean like: "+robbery -bank".
    """
    conn = connect_db()
    cursor = conn.cursor(dictionary=True)

    # NATURAL LANGUAGE MODE (simple)
    sql = """
        SELECT
            id, uid, name, nationality, date_of_birth, crimes,
            MATCH(name, crimes) AGAINST(%s IN NATURAL LANGUAGE MODE) AS score
        FROM criminal_person_raw
        WHERE MATCH(name, crimes) AGAINST(%s IN NATURAL LANGUAGE MODE)
        ORDER BY score DESC
        LIMIT 10
    """

    cursor.execute(sql, (query, query))
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    if rows:
        print(f"\n🔍 FULLTEXT search results for: \"{query}\"")
        for row in rows:
            print("-" * 50)
            print(f"Score: {row.pop('score')}")
            for k, v in row.items():
                print(f"  {k}: {v}")
    else:
        print(f"\nNo results for FULLTEXT search: \"{query}\"")



def main():
    print("=== Simple Criminal Check ===")

    # ---- Check by UID ----
    uid = input("Enter FBI uid to check (or press Enter to skip): ").strip()
    if uid:
        check_criminal_by_uid(uid)

    # ---- Check by Name (exact) ----
    name = input("\nEnter exact name to check (or press Enter to skip): ").strip()
    if name:
        nat = input("  Nationality filter (optional, press Enter to skip): ").strip()
        dob = input("  Date of birth filter (exact text as in DB, optional): ").strip()

        nationality = nat if nat else None
        date_of_birth = dob if dob else None

        check_criminal_by_name(name, nationality, date_of_birth)

    # ---- FULLTEXT search ----
    ft_query = input("\nEnter FULLTEXT query (words about crime, or press Enter to skip): ").strip()
    if ft_query:
        search_criminal_fulltext(ft_query)


if __name__ == "__main__":
    main()
