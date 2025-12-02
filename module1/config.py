# config.py

# ---------- MySQL CONFIG ----------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root",  # <-- CHANGE THIS
    "database": "fraud_screening",
}

# ---------- REDIS CONFIG ----------
REDIS_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "db": 0,           # default
    "decode_responses": True,  # store strings, not bytes
}
