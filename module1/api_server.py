# api_server.py

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path


import json

# import your existing modules
import criminal_ingest
import good_people_ingest
import load_criminals_to_mysql
import load_good_people_to_mysql
import redis_sync

from mysql_utils import get_mysql_connection
from redis_utils import get_redis_connection
from es_utils import get_es_client
from es_index_criminals import INDEX_NAME as ES_CRIM_INDEX
from mysql_fulltext_search import (
    search_fulltext_natural,
    search_fulltext_boolean,
)

app = FastAPI(title="Crime Screening API")

# Allow frontend (webui) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for local dev; tighten in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Path to the webui folder (../webui from module1)
BASE_DIR = Path(__file__).resolve().parent
WEBUI_DIR = BASE_DIR.parent / "webui"

# Serve static files (CSS, JS)
app.mount("/static", StaticFiles(directory=WEBUI_DIR), name="static")


@app.get("/")
def serve_index():
    """
    Serve the main HTML file for the UI.
    """
    index_path = WEBUI_DIR / "index.html"
    return FileResponse(index_path)



class StatusResponse(BaseModel):
    ok: bool
    message: str


class ScreenResult(BaseModel):
    found: bool
    source: Optional[str] = None
    data: Optional[Dict[str, Any]] = None


class SearchHit(BaseModel):
    score: Optional[float] = None
    uid: Optional[str] = None
    name: Optional[str] = None
    nationality: Optional[str] = None
    date_of_birth: Optional[str] = None
    crimes: Optional[str] = None


# ---------- TASK ENDPOINTS (buttons) ----------


@app.post("/tasks/fetch_criminals", response_model=StatusResponse)
def fetch_criminals():
    criminal_ingest.main()
    return StatusResponse(ok=True, message="criminal_ingest completed.")


@app.post("/tasks/load_criminals_to_mysql", response_model=StatusResponse)
def load_criminals_to_mysql_task():
    load_criminals_to_mysql.load_criminals()
    return StatusResponse(ok=True, message="load_criminals_to_mysql completed.")


@app.post("/tasks/fetch_good_people", response_model=StatusResponse)
def fetch_good_people():
    good_people_ingest.main()
    return StatusResponse(ok=True, message="good_people_ingest completed.")


@app.post("/tasks/load_good_people_to_mysql", response_model=StatusResponse)
def load_good_people_to_mysql_task():
    load_good_people_to_mysql.load_good_people()
    return StatusResponse(ok=True, message="load_good_people_to_mysql completed.")


@app.post("/tasks/sync_redis", response_model=StatusResponse)
def sync_redis_task():
    redis_sync.main()
    return StatusResponse(ok=True, message="Redis sync (criminals + good_person) completed.")


@app.post("/tasks/es_reindex_criminals", response_model=StatusResponse)
def es_reindex_criminals():
    from es_index_criminals import main as es_index_main

    es_index_main()
    return StatusResponse(ok=True, message="Elasticsearch criminals_index recreated and reindexed.")


# ---------- SCREENING ENDPOINTS ----------


@app.get("/screen/criminal", response_model=ScreenResult)
def screen_criminal(uid: str = Query(...)):
    """
    Check a criminal by uid using Redis first, then MySQL.
    """
    r = get_redis_connection()
    key = f"CRIM:UID:{uid}"
    val = r.get(key)

    if val:
        data = json.loads(val)
        return ScreenResult(found=True, source="redis", data=data)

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
        return ScreenResult(found=True, source="mysql", data=row)

    return ScreenResult(found=False, source=None, data=None)


@app.get("/screen/good_person", response_model=ScreenResult)
def screen_good_person(external_id: str = Query(...)):
    """
    Check good_person by external_id using Redis first, then MySQL.
    """
    r = get_redis_connection()
    key = f"GOOD:EXT:{external_id}"
    val = r.get(key)

    if val:
        data = json.loads(val)
        return ScreenResult(found=True, source="redis", data=data)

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
        (external_id,),
    )
    row = cursor.fetchone()
    cursor.close()
    conn.close()

    if row:
        # convert datetime to string if present
        if row.get("date_of_birth") is not None:
            row["date_of_birth"] = str(row["date_of_birth"])
        return ScreenResult(found=True, source="mysql", data=row)

    return ScreenResult(found=False, source=None, data=None)


# ---------- ELASTICSEARCH SEARCH ----------


@app.get("/search/es_criminals", response_model=List[SearchHit])
def es_search_criminals(name: str, nationality: Optional[str] = None, size: int = 10):
    es = get_es_client()

    # handle missing index gracefully
    if not es.indices.exists(index=ES_CRIM_INDEX):
        return []

    must_clauses = []
    filter_clauses = []

    if name:
        must_clauses.append({
            "multi_match": {
                "query": name,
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

    resp = es.search(index=ES_CRIM_INDEX, body=body)
    hits = []
    for hit in resp["hits"]["hits"]:
        src = hit["_source"]
        hits.append(SearchHit(
            score=hit["_score"],
            uid=src.get("uid"),
            name=src.get("name"),
            nationality=src.get("nationality"),
            date_of_birth=src.get("date_of_birth"),
            crimes=src.get("crimes"),
        ))
    return hits


# ---------- MYSQL FULLTEXT SEARCH ----------


@app.get("/search/mysql_fulltext", response_model=List[SearchHit])
def mysql_fulltext_search(query: str, mode: str = "natural", limit: int = 10):
    """
    MySQL FULLTEXT on (name, crimes).
    mode = 'natural' or 'boolean'
    """
    if mode == "boolean":
        rows = search_fulltext_boolean(query, limit=limit)
        hits = []
        for row in rows:
            hits.append(SearchHit(
                score=None,
                uid=row.get("uid"),
                name=row.get("name"),
                nationality=row.get("nationality"),
                date_of_birth=str(row.get("date_of_birth")),
                crimes=row.get("crimes"),
            ))
        return hits
    else:
        rows = search_fulltext_natural(query, limit=limit)
        hits = []
        for row in rows:
            hits.append(SearchHit(
                score=row.get("score"),
                uid=row.get("uid"),
                name=row.get("name"),
                nationality=row.get("nationality"),
                date_of_birth=str(row.get("date_of_birth")),
                crimes=row.get("crimes"),
            ))
        return hits
