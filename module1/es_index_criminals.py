# es_index_criminals.py

from elasticsearch import helpers
from mysql_utils import get_mysql_connection
from es_utils import get_es_client

INDEX_NAME = "criminals_index"


def create_criminals_index(es):
    """
    Create an Elasticsearch index for criminals with a useful mapping.
    If the index exists, delete and recreate (for dev).
    """
    if es.indices.exists(index=INDEX_NAME):
        print(f"Index '{INDEX_NAME}' already exists. Deleting it for a fresh setup...")
        es.indices.delete(index=INDEX_NAME)

    mapping = {
        "mappings": {
            "properties": {
                "uid": {"type": "keyword"},
                "name": {
                    "type": "text",
                    "fields": {
                        "keyword": {"type": "keyword"}
                    }
                },
                "sex": {"type": "keyword"},
                "nationality": {"type": "keyword"},
                "date_of_birth": {"type": "keyword"},  # keep as text for now
                "crimes": {"type": "text"},
            }
        }
    }

    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"Created index '{INDEX_NAME}' with mapping.")


def fetch_criminals_from_mysql():
    """
    Fetch all criminals from MySQL.
    """
    conn = get_mysql_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT id, uid, name, sex, nationality, date_of_birth, crimes
        FROM criminal_person_raw
    """)

    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    print(f"Fetched {len(rows)} rows from criminal_person_raw.")
    return rows


def bulk_index_criminals(es, rows):
    """
    Bulk index rows into Elasticsearch.
    """
    actions = []
    for row in rows:
        doc_id = row["id"]  # use MySQL PK as ES document ID
        actions.append({
            "_index": INDEX_NAME,
            "_id": doc_id,
            "_source": {
                "uid": row["uid"],
                "name": row["name"],
                "sex": row["sex"],
                "nationality": row["nationality"],
                "date_of_birth": row["date_of_birth"],
                "crimes": row["crimes"],
            },
        })

    if not actions:
        print("No documents to index.")
        return

    helpers.bulk(es, actions)
    print(f"Indexed {len(actions)} documents into '{INDEX_NAME}'.")


def main():
    print("=== Elasticsearch Criminals Indexing ===")
    es = get_es_client()

    create_criminals_index(es)
    rows = fetch_criminals_from_mysql()
    bulk_index_criminals(es, rows)

    print("=== Done indexing criminals into Elasticsearch ===")


if __name__ == "__main__":
    main()
