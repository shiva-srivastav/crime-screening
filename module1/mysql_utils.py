# mysql_utils.py

import mysql.connector
from config import DB_CONFIG


def get_mysql_connection():
    """
    Create a new MySQL connection using DB_CONFIG.
    Remember to close it (conn.close()) when done.
    """
    return mysql.connector.connect(**DB_CONFIG)
