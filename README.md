
# Crime Screening System

This project is a small end-to-end prototype of a real-time crime / KYC screening system.

It shows how to combine:

- MySQL as system of record
- Redis as an in-memory cache for ultra-fast ID checks
- Elasticsearch for fuzzy text search (names, crime descriptions)
- FastAPI as the backend API
- A simple HTML/CSS/JavaScript UI

The goal is that a new developer can clone this repo, follow this README, and have the full system running locally.

---

## 1. Problem Statement

Banks and financial institutions must detect whether a person involved in a transaction appears in a criminal database (watchlist) or a trusted customer database, within a strict latency budget (for example, 0.8 seconds per transaction).

This project simulates that flow:

- Criminal data is fetched from a public API and stored locally.
- “Good people” data is fetched from a public API and stored locally.
- Data is persisted in MySQL with appropriate indexes.
- Redis stores a subset of the data for fast exact lookups (by ID).
- Elasticsearch indexes criminal records for fuzzy search by name / crimes.
- A FastAPI backend exposes endpoints to:
  - refresh data
  - sync to Redis
  - reindex to Elasticsearch
  - screen individuals
  - run full-text searches in MySQL and Elasticsearch
- A simple HTML UI calls these APIs.

This is a learning/teaching project, not a production-ready compliance system.

---

## 2. Technology Overview

- **Python** (recommended 3.11) – main language
- **MySQL** – main relational database
- **Redis** – in-memory key–value store for fast screening by ID
- **Elasticsearch** – search engine for fuzzy name/crime search
- **FastAPI** – HTTP API layer
- **HTML/CSS/JavaScript** – browser UI

### Index types and where they are used

- **MySQL BTREE indexes**
  - For filtering by UID, external_id, nationality, name+date_of_birth, etc.
- **MySQL FULLTEXT index**
  - On `criminal_person_raw(name, crimes)` to search “gun, pistol, knife” etc.
- **Redis**
  - Key–value lookup (e.g. `CRIM:UID:<uid>`, `GOOD:EXT:<external_id>`).
- **Elasticsearch inverted index**
  - Text search with fuzziness on `name` and `crimes`.

---

## 3. Project Structure

Assuming root folder `crime_screening_project`:

```text
crime_screening_project/
  module1/
    api_server.py              # FastAPI app
    cli_menu.py                # Optional CLI menu (not required for UI)
    config.py                  # MySQL and Redis configuration
    criminal_ingest.py         # Fetch criminal data from API into Excel
    good_people_ingest.py      # Fetch “good people” data into Excel
    load_criminals_to_mysql.py # Load criminals.xlsx into MySQL
    load_good_people_to_mysql.py
    mysql_utils.py             # MySQL connection helper
    redis_utils.py             # Redis connection helper
    redis_sync.py              # Sync MySQL data into Redis
    es_utils.py                # Elasticsearch client helper
    es_index_criminals.py      # Index criminals from MySQL into ES
    es_search_criminals.py     # CLI ES search (optional)
    mysql_fulltext_search.py   # FULLTEXT search helper (CLI + API)
    requirements.txt           # Python dependencies
    venv/                      # Python virtual environment
    data/
      criminals.xlsx
      good_people.xlsx
    sql/
      (optional SQL scripts)
    webui/
      index.html               # Frontend HTML
      styles.css               # Frontend CSS
      app.js                   # Frontend JS
````

---

## 4. Python Environment Setup

### 4.1 Install Python

Install Python 3.11 from python.org and ensure `python` is on your PATH.

### 4.2 Create virtual environment

From `module1`:

```bash
cd crime_screening_project/module1

python -m venv venv
```

### 4.3 Activate virtual environment (Windows, PowerShell)

```bash
.\venv\Scripts\activate
```

You should see `(venv)` in your prompt.

### 4.4 Install required libraries

Create `requirements.txt` as:

```text
fastapi
uvicorn[standard]
requests
mysql-connector-python
redis
elasticsearch
pandas
openpyxl
```

Then install:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 5. MySQL Setup

### 5.1 Install MySQL

Install MySQL Server (e.g. 8.x) and a client (MySQL Workbench or CLI).

### 5.2 Create database

```sql
CREATE DATABASE fraud_screening;
```

### 5.3 Create tables

Use the following schema.

```sql
USE fraud_screening;

CREATE TABLE criminal_person_raw (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    uid VARCHAR(100) NOT NULL,
    name VARCHAR(255),
    sex VARCHAR(50),
    nationality VARCHAR(100),
    date_of_birth VARCHAR(100),  -- keep as text (source formats vary)
    crimes TEXT,

    -- indexes
    UNIQUE KEY ux_criminal_uid (uid),
    INDEX idx_criminal_name_dob (name, date_of_birth),
    INDEX idx_criminal_nationality (nationality)
);

CREATE TABLE good_person (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    external_id VARCHAR(100),        -- UUID from RandomUser
    full_name VARCHAR(255),
    gender VARCHAR(10),
    date_of_birth DATETIME NULL,
    country VARCHAR(100),
    email VARCHAR(255),
    id_type VARCHAR(100),
    id_value VARCHAR(100),

    UNIQUE KEY ux_good_external_id (external_id),
    INDEX idx_good_id_type_value (id_type, id_value),
    INDEX idx_good_name_dob (full_name, date_of_birth)
);
```

### 5.4 Add FULLTEXT index for crime search

```sql
ALTER TABLE criminal_person_raw
ADD FULLTEXT INDEX ft_criminal_name_crimes (name, crimes);
```

This allows `MATCH(name, crimes) AGAINST(...)` queries.

### 5.5 Configure DB credentials

In `module1/config.py`:

```python
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "YOUR_ROOT_PASSWORD_HERE",
    "database": "fraud_screening",
}

REDIS_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "db": 0,
    "decode_responses": True,
}
```

Change `user` and `password` to match your MySQL installation.

---

## 6. Redis Setup

### 6.1 Install Redis (Windows)

Typical options:

* Use a Windows Redis port (e.g. Memurai), or
* Use WSL2 + Linux Redis.

For Memurai:

1. Download and install Memurai.
2. Ensure the Memurai service is running (Services panel).
3. It should listen on `localhost:6379`.

### 6.2 Test Redis from Python

In the already activated `venv`:

```bash
python
```

```python
import redis
from config import REDIS_CONFIG

r = redis.Redis(
    host=REDIS_CONFIG["host"],
    port=REDIS_CONFIG["port"],
    db=REDIS_CONFIG["db"],
    decode_responses=REDIS_CONFIG["decode_responses"],
)
print(r.ping())
```

You should see:

```text
True
```

### 6.3 Redis concept in this project

* Redis is used as a simple key–value cache.
* Keys:

  * `CRIM:UID:<uid>` → JSON record from `criminal_person_raw`
  * `GOOD:EXT:<external_id>` → JSON record from `good_person`
* For a transaction:

  * The system checks Redis first (very fast, in memory).
  * If not found, it falls back to MySQL.

Redis is not the system of record; it is a speed layer.

---

## 7. Elasticsearch Setup

### 7.1 Install Elasticsearch

Install Elasticsearch 8.x (ZIP) on Windows.

Assume it is unpacked at:

```text
C:\elasticsearch-8.x\
```

### 7.2 Start Elasticsearch without security (for local development)

From a new terminal:

```bash
cd C:\elasticsearch-8.x\bin
elasticsearch.bat -E xpack.security.enabled=false -E xpack.security.http.ssl.enabled=false
```

Leave this window running.

Elasticsearch is now at:

```text
http://localhost:9200
```

### 7.3 Configure Elasticsearch client in Python

In `module1/es_utils.py`:

```python
from elasticsearch import Elasticsearch

ES_HOST = "http://localhost:9200"

def get_es_client():
    return Elasticsearch(ES_HOST)
```

### 7.4 Elasticsearch concept in this project

* Elasticsearch stores indexed copies of `criminal_person_raw`.
* Fields: `uid`, `name`, `sex`, `nationality`, `date_of_birth`, `crimes`.
* Used for fuzzy search:

  * Searching by partial name
  * Handling typos
  * Ranking results by relevance

It is complementary to MySQL:

* MySQL: strong structure, relational joins, exact filters.
* Elasticsearch: free text search and scoring.

---

## 8. FastAPI Backend Setup

`api_server.py` defines the FastAPI application and serves both:

* The JSON API endpoints
* The static frontend (HTML/CSS/JS) from `webui/`.

Start the server from `module1`:

```bash
cd crime_screening_project/module1
.\venv\Scripts\activate

uvicorn api_server:app --reload
```

Backend will run at:

```text
http://127.0.0.1:8000
```

---

## 9. Frontend (HTML/CSS/JS UI)

The frontend lives in `module1/webui`:

* `index.html` – structure and layout
* `styles.css` – basic styling
* `app.js` – calls the FastAPI endpoints using `fetch`

FastAPI is configured in `api_server.py` to:

* Serve `index.html` at `/`
* Serve static files at `/static/...`

Open the UI in a browser:

```text
http://127.0.0.1:8000/
```

You will see sections:

* Module 1 – Data Ingest
* Module 3 – Redis Sync & Screening
* Module 4 – Elasticsearch Search
* MySQL FULLTEXT Search
* Result (JSON output)

---

## 10. Python Scripts and Responsibilities

Brief description of each key Python module:

* `config.py`

  * Contains `DB_CONFIG` and `REDIS_CONFIG`.

* `mysql_utils.py`

  * `get_mysql_connection()` – returns a MySQL connection using `DB_CONFIG`.

* `redis_utils.py`

  * `get_redis_connection()` – returns a Redis client using `REDIS_CONFIG`.

* `criminal_ingest.py`

  * Calls a public API (FBI Wanted or similar) to fetch criminal data.
  * Normalizes and writes into `data/criminals.xlsx`.

* `good_people_ingest.py`

  * Calls RandomUser API or similar.
  * Normalizes and writes into `data/good_people.xlsx`.

* `load_criminals_to_mysql.py`

  * Reads `data/criminals.xlsx`.
  * Inserts into `criminal_person_raw`, skipping rows where `uid` already exists.

* `load_good_people_to_mysql.py`

  * Reads `data/good_people.xlsx`.
  * Inserts into `good_person`, skipping duplicates by `external_id` and `(id_type, id_value)`.

* `redis_sync.py`

  * Reads all rows from `criminal_person_raw` and `good_person`.
  * Writes Redis keys:

    * `CRIM:UID:<uid>`
    * `GOOD:EXT:<external_id>`

* `es_utils.py`

  * Creates an Elasticsearch client.

* `es_index_criminals.py`

  * Creates `criminals_index` in Elasticsearch with a mapping.
  * Reads all rows from `criminal_person_raw`.
  * Bulk indexes them into ES.

* `mysql_fulltext_search.py`

  * Implements MySQL FULLTEXT search in natural and boolean mode.
  * Exposes `search_fulltext_natural`, `search_fulltext_boolean`, and a CLI helper.

* `es_search_criminals.py` (optional CLI)

  * Performs fuzzy search against Elasticsearch `criminals_index`.

* `cli_menu.py` (optional CLI UI)

  * Text menu to run tasks from the terminal (useful for debugging).

* `api_server.py`

  * FastAPI application.
  * Mounts static `webui` folder.
  * Exposes all task, screening, and search endpoints.

---

## 11. Data Sources

* **Criminal data**

  * Fetched from a public API (e.g. FBI Wanted API).
  * Stored as `data/criminals.xlsx`.
  * Loaded into `criminal_person_raw` table.

* **Good people data**

  * Fetched from RandomUser or similar API.
  * Stored as `data/good_people.xlsx`.
  * Loaded into `good_person` table.

All API calling code is inside `criminal_ingest.py` and `good_people_ingest.py`.

---

## 12. API Endpoints

Base URL: `http://127.0.0.1:8000`

### 12.1 Task endpoints (triggered by UI buttons)

* `POST /tasks/fetch_criminals`

  * Calls `criminal_ingest.main()`.
  * Refreshes `criminals.xlsx`.

* `POST /tasks/load_criminals_to_mysql`

  * Calls `load_criminals_to_mysql.load_criminals()`.
  * Inserts new criminals into MySQL.

* `POST /tasks/fetch_good_people`

  * Calls `good_people_ingest.main()`.

* `POST /tasks/load_good_people_to_mysql`

  * Calls `load_good_people_to_mysql.load_good_people()`.

* `POST /tasks/sync_redis`

  * Calls `redis_sync.main()`.
  * Repopulates Redis keys from MySQL.

* `POST /tasks/es_reindex_criminals`

  * Calls `es_index_criminals.main()`.
  * Recreates and reindexes `criminals_index` in Elasticsearch.

All these return:

```json
{
  "ok": true,
  "message": "..."
}
```

### 12.2 Screening endpoints

* `GET /screen/criminal?uid=<uid>`

  * Checks Redis key `CRIM:UID:<uid>`.
  * If missing, queries MySQL `criminal_person_raw`.
  * Response:

    ```json
    {
      "found": true,
      "source": "redis",        // or "mysql" or null
      "data": { ... }           // record fields
    }
    ```

* `GET /screen/good_person?external_id=<external_id>`

  * Same pattern, but looks in `GOOD:EXT:<external_id>` and MySQL `good_person`.

### 12.3 Elasticsearch search endpoint

* `GET /search/es_criminals?name=<query>&nationality=<optional>&size=<N>`

  * Runs fuzzy search on ES index `criminals_index`.
  * Returns a list of:

    ```json
    [
      {
        "score": 12.34,
        "uid": "...",
        "name": "...",
        "nationality": "...",
        "date_of_birth": "...",
        "crimes": "..."
      },
      ...
    ]
    ```

### 12.4 MySQL FULLTEXT search endpoint

* `GET /search/mysql_fulltext?query=<q>&mode=<natural|boolean>&limit=<N>`

  * Performs FULLTEXT search on `(name, crimes)` in MySQL.
  * In `natural` mode, includes a `score`.
  * Returns list of `SearchHit` objects.

---

## 13. Typical Workflow

1. Start MySQL, Redis, Elasticsearch.

2. Activate Python venv and start FastAPI:

   ```bash
   cd crime_screening_project/module1
   .\venv\Scripts\activate
   uvicorn api_server:app --reload
   ```

3. Open UI:

   ```text
   http://127.0.0.1:8000/
   ```

4. In the UI:

   * Module 1: fetch and load criminals and good people into MySQL.
   * Module 3: sync MySQL into Redis.
   * Module 4: reindex criminals into Elasticsearch.
   * Try screening by UID / external_id.
   * Try searching crimes by name:

     * MySQL FULLTEXT
     * Elasticsearch fuzzy search

This README should give enough detail for any developer to clone the project, set up the environment, understand the components, and run the full pipeline end-to-end.
