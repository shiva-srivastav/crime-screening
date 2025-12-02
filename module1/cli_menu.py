# cli_menu.py

import json

import criminal_ingest
import good_people_ingest
import load_criminals_to_mysql
import load_good_people_to_mysql
import redis_sync

from mysql_utils import get_mysql_connection
from redis_utils import get_redis_connection
from es_index_criminals import main as es_index_criminals_main
from es_search_criminals import search_criminals_by_name
from mysql_fulltext_search import interactive_fulltext_search


def action_mysql_fulltext_search():
    """
    Run MySQL FULLTEXT search (name + crimes) without Redis/Elasticsearch.
    """
    interactive_fulltext_search()

def action_fetch_criminals():
    print("\n=== Fetch / Update criminal data from FBI API ===")
    criminal_ingest.main()
    print("Done.\n")


def action_load_criminals_to_mysql():
    print("\n=== Load criminals.xlsx into MySQL ===")
    load_criminals_to_mysql.load_criminals()
    print("Done.\n")


def action_fetch_good_people():
    print("\n=== Fetch / Update good people from RandomUser API ===")
    good_people_ingest.main()
    print("Done.\n")


def action_load_good_people_to_mysql():
    print("\n=== Load good_people.xlsx into MySQL ===")
    load_good_people_to_mysql.load_good_people()
    print("Done.\n")


def action_sync_redis():
    print("\n=== Sync MySQL data into Redis ===")
    redis_sync.main()
    print("Done.\n")


def action_check_criminal():
    print("\n=== Check criminal by UID (Redis + MySQL) ===")
    uid = input("Enter UID: ").strip()
    if not uid:
        print("No UID entered.\n")
        return

    r = get_redis_connection()
    key = f"CRIM:UID:{uid}"
    val = r.get(key)

    if val:
        print("\n Found in Redis (CRIM:UID)")
        data = json.loads(val)
        for k, v in data.items():
            print(f"  {k}: {v}")
        print()
        return

    print("Not in Redis, checking MySQL...")

    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
        WHERE uid = %s
        LIMIT 1
        """,
        (uid,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row:
        print("\n Found in MySQL")
        for k, v in row.items():
            print(f"  {k}: {v}")
    else:
        print("\n No such criminal UID found.")
    print()


def action_check_good_person():
    print("\n=== Check good person by external_id (Redis + MySQL) ===")
    ext_id = input("Enter external_id: ").strip()
    if not ext_id:
        print("No external_id entered.\n")
        return

    r = get_redis_connection()
    key = f"GOOD:EXT:{ext_id}"
    val = r.get(key)

    if val:
        print("\n Found in Redis (GOOD:EXT)")
        data = json.loads(val)
        for k, v in data.items():
            print(f"  {k}: {v}")
        print()
        return

    print("Not in Redis, checking MySQL...")

    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        SELECT external_id, full_name, gender, date_of_birth,
               country, email, id_type, id_value
        FROM good_person
        WHERE external_id = %s
        LIMIT 1
        """,
        (ext_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row:
        print("\n Found in MySQL")
        for k, v in row.items():
            print(f"  {k}: {v}")
    else:
        print("\n No such external_id found.")
    print()

def action_es_index_criminals():
    print("\n=== Reindex criminals from MySQL into Elasticsearch ===")
    es_index_criminals_main()
    print("Done.\n")


def action_es_search_criminals():
    print("\n=== Search criminals in Elasticsearch (fuzzy name search) ===")
    name = input("Enter name (or partial, typos allowed): ").strip()
    nat = input("Filter by nationality (optional, Enter to skip): ").strip()
    nationality = nat if nat else None

    if not name:
        print("No name entered.\n")
        return

    search_criminals_by_name(name_query=name, nationality=nationality, size=10)
    print()


def main_menu():
    while True:
        print("======================================")
        print(" Crime Screening System - CLI Menu")
        print("======================================")
        print("1) Fetch / update criminal data (FBI API -> Excel)")
        print("2) Load criminals.xlsx into MySQL")
        print("3) Fetch / update good people data (RandomUser -> Excel)")
        print("4) Load good_people.xlsx into MySQL")
        print("5) Sync MySQL data into Redis")
        print("6) Check criminal by UID (Redis + MySQL)")
        print("7) Check good person by external_id (Redis + MySQL)")
        print("8) Reindex criminals into Elasticsearch (from MySQL)")
        print("9) Search criminals by name in Elasticsearch")
        print("10) FULLTEXT search in MySQL (name + crimes)")
        print("0) Exit")
        choice = input("Select an option: ").strip()

        if choice == "1":
            action_fetch_criminals()
        elif choice == "2":
            action_load_criminals_to_mysql()
        elif choice == "3":
            action_fetch_good_people()
        elif choice == "4":
            action_load_good_people_to_mysql()
        elif choice == "5":
            action_sync_redis()
        elif choice == "6":
            action_check_criminal()
        elif choice == "7":
            action_check_good_person()
        elif choice == "8":
            action_es_index_criminals()
        elif choice == "9":
            action_es_search_criminals()
        elif choice == "10":
            action_mysql_fulltext_search()
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("Invalid choice, please try again.\n")



if __name__ == "__main__":
    main_menu()
