# load_criminals_to_mysql.py

import mysql.connector
import pandas as pd
from pathlib import Path

# Paths to our data
DATA_DIR = Path("data")
CRIMINAL_EXCEL_PATH = DATA_DIR / "criminals.xlsx"

# MySQL connection settings – CHANGE password (and others if needed)
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",  # <- put your password
    "database": "fraud_screening",
}


def get_existing_criminal_uids():
    """
    Read existing uid values from criminal_person_raw
    so we know which records to skip.
    """
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    cursor.execute("SELECT uid FROM criminal_person_raw")

    existing_uids = set()
    for (uid,) in cursor.fetchall():
        if uid is not None:
            existing_uids.add(str(uid))

    cursor.close()
    conn.close()

    print(f"Existing uid count in DB: {len(existing_uids)}")
    return existing_uids


def clean_str(value):
    """
    Convert pandas values to safe Python types for MySQL.
    - NaN or None -> None
    - Otherwise -> string
    """
    if value is None or pd.isna(value):
        return None
    return str(value)


def load_criminals():
    # 1) Check Excel exists
    if not CRIMINAL_EXCEL_PATH.exists():
        print(f"Excel file not found: {CRIMINAL_EXCEL_PATH}")
        print("Make sure criminals.xlsx exists in the data/ folder.")
        return

    print(f"Loading Excel: {CRIMINAL_EXCEL_PATH}")
    df = pd.read_excel(CRIMINAL_EXCEL_PATH)

    # 2) Ensure expected columns exist
    expected_cols = [
        "uid",
        "name",
        "sex",
        "nationality",
        "date_of_birth",
        "crimes",
    ]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = None

    # 3) Get existing uids from MySQL
    existing_uids = get_existing_criminal_uids()

    # 4) Connect to MySQL
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    insert_sql = """
        INSERT INTO criminal_person_raw (
            uid, name, sex, nationality, date_of_birth, crimes
        )
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    rows_total = 0
    rows_inserted = 0
    rows_skipped_existing = 0

    for _, row in df.iterrows():
        rows_total += 1

        uid_raw = row.get("uid")
        if uid_raw is None or pd.isna(uid_raw):
            # skip rows without uid (we need this as unique key)
            rows_skipped_existing += 1
            continue

        uid = clean_str(uid_raw)

        # Skip if uid already exists in DB
        if uid in existing_uids:
            rows_skipped_existing += 1
            continue

        data = (
            uid,
            clean_str(row.get("name")),
            clean_str(row.get("sex")),
            clean_str(row.get("nationality")),
            clean_str(row.get("date_of_birth")),  # stored as VARCHAR(100) in DB
            clean_str(row.get("crimes")),
        )

        cursor.execute(insert_sql, data)
        rows_inserted += 1

        # Update our in-memory set so we don't insert duplicates
        existing_uids.add(uid)

    conn.commit()
    cursor.close()
    conn.close()

    print(f"Total Excel rows processed: {rows_total}")
    print(f"Inserted NEW rows into criminal_person_raw: {rows_inserted}")
    print(f"Skipped (already existed or missing uid): {rows_skipped_existing}")


if __name__ == "__main__":
    load_criminals()
