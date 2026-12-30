"""Database connection. Settings come from the .env file."""
import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def connect(db_name=None):
    """Create the database if it is missing, then connect to it."""
    name = db_name or os.getenv("DB_NAME", "maintenance")
    if not name.replace("_", "").isalnum():
        raise ValueError("DB_NAME may only use letters, numbers and _")
    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
    )
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{name}`")
    conn.select_db(name)
    return conn
