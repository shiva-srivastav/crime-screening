import requests
import pandas as pd
from pathlib import Path

# --- Configuration constants ---

# FBI Most Wanted API base URL
FBI_API_URL = "https://api.fbi.gov/wanted/v1/list"

# Where we store our criminals Excel and SQL output
DATA_DIR = Path("data")
SQL_DIR = Path("sql")
CRIMINAL_EXCEL_PATH = DATA_DIR / "criminals.xlsx"
SQL_OUTPUT_PATH = SQL_DIR / "insert_criminals.sql"

# Columns we will keep in the Excel file
COLUMNS = [
    "uid",            # unique ID from FBI
    "name",           # person name
    "sex",            # sex
    "nationality",    # nationality
    "date_of_birth",  # first date of birth used
    "crimes"          # joined subjects
]


# --- Helper: fetch FBI wanted data ---


def fetch_fbi_criminals(max_pages: int = 5) -> list[dict]:
    """
    Fetch wanted people from the FBI API.
    We limit to max_pages to avoid downloading everything in one go.
    """
    all_records: list[dict] = []

    for page in range(1, max_pages + 1):
        print(f"Fetching page {page} from FBI API...")
        resp = requests.get(FBI_API_URL, params={"page": page}, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        items = data.get("items", [])
        if not items:
            print("No more items returned by API.")
            break

        for item in items:
            uid = item.get("uid")
            # FBI uses "title" as the main name in many results
            name = item.get("title") or item.get("name")
            sex = item.get("sex")
            nationality = item.get("nationality")

            # dates_of_birth_used is usually a list; we take the first one if present
            dob_list = item.get("dates_of_birth_used") or []
            dob = dob_list[0] if dob_list else None

            subjects = item.get("subjects") or []
            crimes = "; ".join(subjects) if subjects else None

            record = {
                "uid": uid,
                "name": name,
                "sex": sex,
                "nationality": nationality,
                "date_of_birth": dob,
                "crimes": crimes,
            }

            all_records.append(record)

    print(f"Fetched {len(all_records)} records from FBI API (before cleaning).")
    return all_records


# --- Helper: load existing Excel ---


def load_existing_criminals() -> pd.DataFrame:
    """
    Load existing criminals.xlsx if it exists.
    Otherwise return an empty DataFrame with the right columns.
    """
    if CRIMINAL_EXCEL_PATH.exists():
        print(f"Loading existing data from {CRIMINAL_EXCEL_PATH} ...")
        df = pd.read_excel(CRIMINAL_EXCEL_PATH)
        # Ensure columns order
        for col in COLUMNS:
            if col not in df.columns:
                df[col] = None
        return df[COLUMNS]
    else:
        print("No existing criminals.xlsx found. Starting fresh.")
        return pd.DataFrame(columns=COLUMNS)


# --- Helper: find new records not yet in Excel ---


def get_new_records(existing_df: pd.DataFrame, fresh_records: list[dict]) -> pd.DataFrame:
    """
    From a list of fresh records (dicts), return only those whose UID
    is not already present in existing_df.
    """
    fresh_df = pd.DataFrame(fresh_records)

    if fresh_df.empty:
        print("No data received from API.")
        return fresh_df

    # Keep only our defined columns (some may be missing -> fill with None)
    for col in COLUMNS:
        if col not in fresh_df.columns:
            fresh_df[col] = None
    fresh_df = fresh_df[COLUMNS]

    # Drop rows without uid (we need uid to identify uniqueness)
    fresh_df = fresh_df.dropna(subset=["uid"])
    fresh_df["uid"] = fresh_df["uid"].astype(str)

    if existing_df.empty:
        print("Existing file is empty. All fetched records are new.")
        return fresh_df

    existing_df["uid"] = existing_df["uid"].astype(str)
    existing_uids = set(existing_df["uid"])

    new_df = fresh_df[~fresh_df["uid"].isin(existing_uids)].copy()
    print(f"Found {len(new_df)} new records (by uid).")
    return new_df


# --- Helper: generate SQL INSERT for new rows ---


def escape_sql_value(value) -> str:
    """
    Very simple SQL string escaper.
    Converts None/NaN to NULL, everything else to a quoted string with ' escaped.
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "NULL"
    s = str(value)
    s = s.replace("'", "''")  # escape single quotes
    return f"'{s}'"


def generate_insert_sql(new_df: pd.DataFrame, table_name: str = "criminal_person_raw") -> str:
    """
    Generate a single multi-row INSERT statement for the given DataFrame.
    """
    if new_df.empty:
        return ""

    values_sql_parts: list[str] = []
    for row in new_df.itertuples(index=False):
        row_values = [
            escape_sql_value(getattr(row, "uid")),
            escape_sql_value(getattr(row, "name")),
            escape_sql_value(getattr(row, "sex")),
            escape_sql_value(getattr(row, "nationality")),
            escape_sql_value(getattr(row, "date_of_birth")),
            escape_sql_value(getattr(row, "crimes")),
        ]
        values_sql_parts.append("(" + ", ".join(row_values) + ")")

    columns_sql = ", ".join(COLUMNS)
    values_sql = ",\n  ".join(values_sql_parts)

    sql = f"INSERT INTO {table_name} ({columns_sql})\nVALUES\n  {values_sql};\n"
    return sql


# --- Main flow ---


def main():
    # Ensure folders exist
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SQL_DIR.mkdir(parents=True, exist_ok=True)

    # Fetch from API
    fresh_records = fetch_fbi_criminals(max_pages=5)

    # Load existing Excel (or empty)
    existing_df = load_existing_criminals()

    # Determine which records are new
    new_df = get_new_records(existing_df, fresh_records)

    if new_df.empty:
        print("No new criminals to append. Excel and SQL not changed.")
        return

    # Append and save Excel
    old_row_count = len(existing_df)
    updated_df = pd.concat([existing_df, new_df], ignore_index=True)

    updated_df.to_excel(CRIMINAL_EXCEL_PATH, index=False)
    print(f"Saved updated Excel to {CRIMINAL_EXCEL_PATH}")

    # Calculate Excel row range (Excel rows start at 1, row 1 is header)
    start_excel_row = old_row_count + 2  # +1 for header, +1 to move to next data row
    end_excel_row = len(updated_df) + 1  # +1 for header
    print(f"Appended {len(new_df)} new records.")
    print(f"In Excel, new rows are from row {start_excel_row} to row {end_excel_row}.")

    # Generate SQL for only the new records
    sql_text = generate_insert_sql(new_df)

    if sql_text:
        with open(SQL_OUTPUT_PATH, "w", encoding="utf-8") as f:
            f.write(sql_text)
        print(f"Wrote INSERT SQL for new records to {SQL_OUTPUT_PATH}")
    else:
        print("No SQL generated (no new records).")


if __name__ == "__main__":
    main()
