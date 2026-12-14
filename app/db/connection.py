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


# one call = one set of connections..i open them once, reuse them for every question,
# and close them when the farmer hangs up
class CallConnections:

    def __init__(self, farmer_id):
        self.farmer_id = farmer_id     # comes from my code (later the phone number), never the ai
        self.farm = None
        self.market = None

    def farm_conn(self):
        # i open it only the first time it's needed, or again if it died
        if self.farm is None or self.farm.closed:
            self.farm = get_farm_connection()
            with self.farm.cursor() as cur:
                # false = the lock stays for the whole connection, so rollback after each query doesn't wipe it
                cur.execute("select set_config('app.farmer_id', %s, false)", (self.farmer_id,))
                cur.execute("set statement_timeout = 5000")
            self.farm.commit()
        return self.farm

    def market_conn(self):
        # market has no farmer lock..everyone's sales
        if self.market is None or self.market.closed:
            self.market = get_marketplace_connection()
            with self.market.cursor() as cur:
                cur.execute("set statement_timeout = 5000")
            self.market.commit()
        return self.market

    def drop_farm(self):
        # the connection died..i throw it away so farm_conn() opens a fresh one with the lock again
        self._close_quietly(self.farm)
        self.farm = None

    def drop_market(self):
        self._close_quietly(self.market)
        self.market = None

    def close(self):
        # the farmer hung up..closing also wipes the farmer lock for good
        self._close_quietly(self.farm)
        self._close_quietly(self.market)
        self.farm = None
        self.market = None

    def _close_quietly(self, conn):
        try:
            if conn is not None:
                conn.close()
        except psycopg2.Error:
            pass