# the only place that opens database connections.
# the urls live in .env, never in code, so no password ends up on github.

import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_farm_connection():
    # farm records, read-only login (farm_agent_ro) with row-level security
    url = os.getenv("DATABASE_URL_AGENT_GENERAL")
    if not url:
        raise RuntimeError("DATABASE_URL_AGENT_GENERAL is missing in my .env file")
    return psycopg2.connect(url)


def get_marketplace_connection():
    # marketplace sales, its own database and its own read-only login
    url = os.getenv("DATABASE_URL_AGENT_MARKETPLACE")
    if not url:
        raise RuntimeError("DATABASE_URL_AGENT_MARKETPLACE is missing in my .env file")
    return psycopg2.connect(url)
