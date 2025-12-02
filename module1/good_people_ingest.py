import requests
import pandas as pd
from pathlib import Path

DATA_DIR = Path("data")
GOOD_PEOPLE_EXCEL = DATA_DIR / "good_people.xlsx"

RANDOMUSER_API_URL = "https://randomuser.me/api/"


def fetch_good_people(count: int = 100) -> list[dict]:
    """
    Fetch 'count' random users from randomuser.me API.
    These represent 'good people' / normal customers for testing.
    """
    print(f"Fetching {count} random users from RandomUser API...")
    resp = requests.get(RANDOMUSER_API_URL, params={"results": count}, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    results = data.get("results", [])
    people: list[dict] = []

    for u in results:
        name_info = u.get("name", {})
        location = u.get("location", {})
        dob_info = u.get("dob", {})
        id_info = u.get("id", {})

        full_name = " ".join(
            x
            for x in [
                name_info.get("title"),
                name_info.get("first"),
                name_info.get("last"),
            ]
            if x
        )

        person = {
            "external_id": u.get("login", {}).get("uuid"),
            "full_name": full_name,
            "gender": u.get("gender"),
            "date_of_birth": dob_info.get("date"),
            "country": location.get("country"),
            "email": u.get("email"),
            "id_type": id_info.get("name"),
            "id_value": id_info.get("value"),
        }
        people.append(person)

    print(f"Fetched {len(people)} good people records.")
    return people


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    people = fetch_good_people(count=100)

    df = pd.DataFrame(people)
    df.to_excel(GOOD_PEOPLE_EXCEL, index=False)
    print(f"Saved {len(df)} good people rows to {GOOD_PEOPLE_EXCEL}")


if __name__ == "__main__":
    main()
