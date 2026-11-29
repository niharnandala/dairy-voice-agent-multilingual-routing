from json import load
import os
import psycopg2
from dotenv import load_dotenv
import re


#i dont wanna spill my secret information and paswords here.so i am gonna load it here using dotenv.
load_dotenv()

def get_connection():

    url=os.getenv("DATABASE_URL_AGENT")
    if not url:
        raise RuntimeError("Database url agent is missing in my .env file")
    return psycopg2.connect(url)



# words I never want in a query the AI writes
BLOCKED_WORDS = [
    "set_config", "set", "reset", "insert", "update", "delete", "drop",
    "alter", "create", "grant", "revoke", "truncate", "copy", "into",
    "pg_sleep", "lock", "call", "execute", "do",
]


def check_sql(sql):
    # gives back (True, "") if the query is safe, or (False, reason) if not
    text = sql.strip()

    # one ; at the very end is fine, I remove it
    if text.endswith(";"):
        text = text[:-1].strip()

    # any ; left means a second statement is hiding in there
    if ";" in text:
        return False, "only one statement is allowed"

    # comments can hide things, so no comments at all
    if "--" in text or "/*" in text:
        return False, "comments are not allowed"

    lower = text.lower()

    # it must start like a read query
    if not (lower.startswith("select") or lower.startswith("with")):
        return False, "only select queries are allowed"

    # postgres system tables and functions start with pg_, I keep the AI out of them
    if "pg_" in lower or "information_schema" in lower:
        return False, "system tables are not allowed"

    # blocked words, checked as whole words so that 'settled' does not trip 'set'
    for word in BLOCKED_WORDS:
        if re.search(r"\b" + word + r"\b", lower):
            return False, "'" + word + "' is not allowed"

    return True, ""

def run_query(sql,farmer_id,max_rows=200):
    #step-1 is to do a safety check, if it fails nothing touches the database
    ok,reason=check_sql(sql)
    if not ok:
        return {"ok":False,"error":reason}

    # step-2 we need to make sure that the retrived data is at most max_rows.

    clean = sql.strip().rstrip(";")
    wrapped = "select * from (" + clean + ") as q limit " + str(max_rows + 1)
    conn=get_connection()

    try:
        cur=conn.cursor()

        #step -3 i am setting the farmer_id for this sesssion, so that it can only fetch the data from this user only but no info from other farmer
        #the app.farmer_id comes from the code .AI doesnot passes it
        cur.execute("select set_config('app.farmer_id',%s,true)",(farmer_id,))

        #step -4 : a query that takes more than 5 sec get stopped
        cur.execute("set local statement_timeout=5000")

        #step 5 , run the AI's query
        cur.execute(wrapped)
        rows=cur.fetchall()
        columns=[col[0] for col in cur.description]

        cut = len(rows) > max_rows
        return {"ok": True, "columns": columns, "rows": rows[:max_rows], "cut": cut}
    except Exception as e:
        # the AI gets this message and can fix its query and try again
        return {"ok": False, "error": str(e)}

    finally:
        # closing ends the transaction, so the farmer id is gone and cannot leak to the next call
        conn.close()




    

