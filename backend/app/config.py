import os
from pathlib import Path

from sqlalchemy import URL

MAX_TEXT_BYTES = int(os.environ.get("MAX_TEXT_BYTES", 100 * 1024))
MAX_FILE_BYTES = int(os.environ.get("MAX_FILE_BYTES", 50 * 1024 * 1024))

FILES_DIR = Path(os.environ.get("FILES_DIR", "/data"))
BROKER_URL = os.environ.get("BROKER_URL", "redis://queue:6379/0")
DATABASE_URL = URL.create(
    "mysql+pymysql",
    username=os.environ.get("MYSQL_USER"),
    password=os.environ.get("MYSQL_PASSWORD"),
    host=os.environ.get("MYSQL_HOST", "db"),
    database=os.environ.get("MYSQL_DATABASE"),
    query={"charset": "utf8mb4"},
)
