# redis_sync.py

import json
from datetime import datetime

from mysql_utils import get_mysql_connection
from redis_utils import get_redis_connection


def sync_criminals_to_redis():
    """
    Load all rows from criminal_person_raw into Redis as:
      CRIM:UID:<uid> -> JSON string
    """
    print("\n[CRIMINALS] Connecting to MySQL...")
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
    """)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    print(f"[CRIMINALS] Fetched {len(rows)} rows from MySQL.")

    r = get_redis_connection()
    count = 0

    for row in rows:
        uid = row.get("uid")
        if not uid:
            continue

        key = f"CRIM:UID:{uid}"
        value = json.dumps({
            "uid": row.get("uid"),
            "name": row.get("name"),
            "sex": row.get("sex"),
            "nationality": row.get("nationality"),
            "date_of_birth": row.get("date_of_birth"),
            "crimes": row.get("crimes"),
        })

        r.set(key, value)
        count += 1

    print(f"[CRIMINALS] Stored {count} CRIM:UID:* keys in Redis.")


def sync_good_people_to_redis():
    """
    Load all rows from good_person into Redis as:
      GOOD:EXT:<external_id> -> JSON string
    """
    print("\n[GOOD_PERSON] Connecting to MySQL...")
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT external_id, full_name, gender, date_of_birth,
               country, email, id_type, id_value
        FROM good_person
    """)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    print(f"[GOOD_PERSON] Fetched {len(rows)} rows from MySQL.")

    r = get_redis_connection()
    count = 0

    for row in rows:
        external_id = row.get("external_id")
        if not external_id:
            continue

        dob = row.get("date_of_birth")
        # Convert datetime to ISO string, or keep None
        if isinstance(dob, (datetime, )):
            dob_str = dob.isoformat()
        else:
            dob_str = str(dob) if dob is not None else None

        key = f"GOOD:EXT:{external_id}"
        value = json.dumps({
            "external_id": row.get("external_id"),
            "full_name": row.get("full_name"),
            "gender": row.get("gender"),
            "date_of_birth": dob_str,
            "country": row.get("country"),
            "email": row.get("email"),
            "id_type": row.get("id_type"),
            "id_value": row.get("id_value"),
        })

        r.set(key, value)
        count += 1

    print(f"[GOOD_PERSON] Stored {count} GOOD:EXT:* keys in Redis.")


def main():
    print("=== Syncing MySQL data to Redis ===")
    sync_criminals_to_redis()
    sync_good_people_to_redis()
    print("\n=== Done syncing to Redis ===")


if __name__ == "__main__":
    main()
