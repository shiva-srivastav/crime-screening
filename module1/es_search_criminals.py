# es_search_criminals.py

from es_utils import get_es_client

INDEX_NAME = "criminals_index"


def search_criminals_by_name(name_query: str, nationality: str | None = None, size: int = 10):
    """
    Fuzzy-ish search by name, optionally filtered by nationality.
    Uses multi_match with fuzziness on 'name' and 'crimes'.
    """
    es = get_es_client()

    must_clauses = []
    filter_clauses = []

    if name_query:
        must_clauses.append({
            "multi_match": {
                "query": name_query,
                "fields": ["name^3", "crimes"],
                "fuzziness": "AUTO"
            }
        })

    if nationality:
        filter_clauses.append({"term": {"nationality": nationality}})

    body = {
        "query": {
            "bool": {
                "must": must_clauses or [{"match_all": {}}],
                "filter": filter_clauses,
            }
        },
        "size": size,
    }

    resp = es.search(index=INDEX_NAME, body=body)
    hits = resp["hits"]["hits"]

    print(f"\nFound {len(hits)} hits for name='{name_query}', nationality='{nationality}':\n")

    for hit in hits:
        src = hit["_source"]
        score = hit["_score"]
        print("----------")
        print(f"Score: {score:.3f}")
        print(f"UID: {src.get('uid')}")
        print(f"Name: {src.get('name')}")
        print(f"Nationality: {src.get('nationality')}")
        print(f"Date of birth: {src.get('date_of_birth')}")
        print(f"Crimes: {src.get('crimes')}")


def main():
    print("=== Elasticsearch Criminal Search ===")
    name = input("Enter name (or partial, typos allowed): ").strip()
    nat = input("Filter by nationality (optional, press Enter to skip): ").strip()

    nationality = nat if nat else None

    if not name:
        print("No name entered, exiting.")
        return

    search_criminals_by_name(name, nationality=nationality, size=10)


if __name__ == "__main__":
    main()
