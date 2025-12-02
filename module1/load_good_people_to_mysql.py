# load_good_people_to_mysql.py

import mysql.connector
import pandas as pd
from pathlib import Path
from datetime import datetime

DATA_DIR = Path("data")
GOOD_PEOPLE_EXCEL = DATA_DIR / "good_people.xlsx"

# MySQL connection settings – CHANGE these as needed
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",  # <-- change to your password
    "database": "fraud_screening",
}


def get_existing_good_keys():
    """
    Read existing external_id and (id_type, id_value) from good_person,
    so we know which records to skip.
    """
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    cursor.execute("SELECT external_id, id_type, id_value FROM good_person")

    existing_external_ids = set()
    existing_id_pairs = set()

    for external_id, id_type, id_value in cursor.fetchall():
        if external_id is not None:
            existing_external_ids.add(str(external_id))

        if id_type is not None and id_value is not None:
            existing_id_pairs.add((str(id_type), str(id_value)))

    cursor.close()
    conn.close()

    print(f"Existing external_id count in DB: {len(existing_external_ids)}")
    print(f"Existing (id_type, id_value) pairs in DB: {len(existing_id_pairs)}")

    return existing_external_ids, existing_id_pairs


def clean_str(value):
    """
    Convert pandas value to string or None.
    """
    if value is None or pd.isna(value):
        return None
    return str(value)


def parse_datetime(value):
    """
    Convert a value (string or pandas Timestamp) into a Python datetime,
    or return None if it can't be parsed.

    RandomUser gives ISO strings like: 1996-07-08T10:05:46.332Z
    """
    if value is None or pd.isna(value):
        return None

    # If it's already a Timestamp (from pandas), convert directly
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    # Otherwise, try to parse string
    try:
        # pd.to_datetime handles many formats including the ISO with Z
        dt = pd.to_datetime(value, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        # Remove timezone info for MySQL DATETIME (which is naive)
        return dt.tz_convert(None).to_pydatetime()
    except Exception:
        return None


def load_good_people():
    # 1) Check Excel exists
    if not GOOD_PEOPLE_EXCEL.exists():
        print(f"Excel file not found: {GOOD_PEOPLE_EXCEL}")
        print("Make sure good_people.xlsx exists in the data/ folder.")
        return

    print(f"Loading Excel: {GOOD_PEOPLE_EXCEL}")
    df = pd.read_excel(GOOD_PEOPLE_EXCEL)

    # 2) Ensure expected columns exist
    expected_cols = [
        "external_id",
        "full_name",
        "gender",
        "date_of_birth",
        "country",
        "email",
        "id_type",
        "id_value",
    ]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = None

    # 3) Get existing keys from MySQL
    existing_external_ids, existing_id_pairs = get_existing_good_keys()

    # 4) Connect to MySQL
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    insert_sql = """
        INSERT INTO good_person (
            external_id, full_name, gender, date_of_birth,
            country, email, id_type, id_value
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """

    rows_total = 0
    rows_inserted = 0
    rows_skipped_existing = 0

    for _, row in df.iterrows():
        rows_total += 1

        external_id_raw = row.get("external_id")
        id_type_raw = row.get("id_type")
        id_value_raw = row.get("id_value")

        external_id = clean_str(external_id_raw)
        id_type = clean_str(id_type_raw)
        id_value = clean_str(id_value_raw)

        # Prepare keys for duplicate check
        key_external = external_id if external_id else None
        key_pair = (id_type, id_value) if id_type and id_value else None

        # Check if already exists
        already_exists = False
        if key_external and key_external in existing_external_ids:
            already_exists = True
        elif key_pair and key_pair in existing_id_pairs:
            already_exists = True

        if already_exists:
            rows_skipped_existing += 1
            continue  # skip insert

        # Parse date_of_birth into proper datetime
        dob_raw = row.get("date_of_birth")
        dob = parse_datetime(dob_raw)

        data = (
            external_id,
            clean_str(row.get("full_name")),
            clean_str(row.get("gender")),
            dob,  # this is a Python datetime or None -> MySQL DATETIME
            clean_str(row.get("country")),
            clean_str(row.get("email")),
            id_type,
            id_value,
        )

        cursor.execute(insert_sql, data)
        rows_inserted += 1

        # Update in-memory sets so we don't insert duplicates in same run
        if key_external:
            existing_external_ids.add(key_external)
        if key_pair:
            existing_id_pairs.add(key_pair)

    conn.commit()
    cursor.close()
    conn.close()

    print(f"Total Excel rows processed: {rows_total}")
    print(f"Inserted NEW rows into good_person: {rows_inserted}")
    print(f"Skipped (already existed in DB): {rows_skipped_existing}")


if __name__ == "__main__":
    load_good_people()
