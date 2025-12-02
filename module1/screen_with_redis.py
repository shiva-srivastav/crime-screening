# screen_with_redis.py

import json

from mysql_utils import get_mysql_connection
from redis_utils import get_redis_connection


# --------- CRIMINAL CHECK (BY UID) ---------


def check_criminal_by_uid(uid: str):
    r = get_redis_connection()
    key = f"CRIM:UID:{uid}"

    value = r.get(key)

    if value:
        print("\n✅ CRIMINAL FOUND IN REDIS (CRIM:UID).")
        data = json.loads(value)
        for k, v in data.items():
            print(f"  {k}: {v}")
        return

    print("\n❌ Not in Redis. Checking MySQL...")

    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
        WHERE uid = %s
        LIMIT 1
    """
    cursor.execute(sql, (uid,))
    row = cursor.fetchone()

    cursor.close()
    conn.close()

    if row:
        print("✅ CRIMINAL FOUND IN MYSQL:")
        for k, v in row.items():
            print(f"  {k}: {v}")
    else:
        print("❌ No such criminal uid in MySQL.")


# --------- GOOD PERSON CHECK (BY external_id) ---------


def check_good_person_by_external_id(external_id: str):
    r = get_redis_connection()
    key = f"GOOD:EXT:{external_id}"

    value = r.get(key)

    if value:
        print("\n✅ GOOD PERSON FOUND IN REDIS (GOOD:EXT).")
        data = json.loads(value)
        for k, v in data.items():
            print(f"  {k}: {v}")
        return

    print("\n❌ Not in Redis. Checking MySQL...")

    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT external_id, full_name, gender, date_of_birth,
               country, email, id_type, id_value
        FROM good_person
        WHERE external_id = %s
        LIMIT 1
    """
    cursor.execute(sql, (external_id,))
    row = cursor.fetchone()

    cursor.close()
    conn.close()

    if row:
        print("✅ GOOD PERSON FOUND IN MYSQL:")
        for k, v in row.items():
            print(f"  {k}: {v}")
    else:
        print("❌ No such external_id in MySQL.")


def main():
    print("=== Redis + MySQL Screening Demo ===\n")
    choice = input("Check (1) criminal by uid or (2) good person by external_id? [1/2]: ").strip()

    if choice == "1":
        uid = input("Enter criminal uid to check: ").strip()
        if uid:
            check_criminal_by_uid(uid)
        else:
            print("No uid entered.")
    elif choice == "2":
        ext_id = input("Enter good_person external_id to check: ").strip()
        if ext_id:
            check_good_person_by_external_id(ext_id)
        else:
            print("No external_id entered.")
    else:
        print("Invalid choice.")


if __name__ == "__main__":
    main()
