from app.db.connection import get_marketplace_connection
from app.tools.farm_db import check_sql
from app.timing import timer


# market data is everyone's past sales, not one farmer's..so no farmer lock here
def run_market_query(sql, max_rows=200):
    with timer("check_sql"):
        ok, reason = check_sql(sql)
    if not ok:
        return {"ok": False, "error": reason}

    clean = sql.strip().rstrip(";")
    wrapped = "select * from (" + clean + ") as q limit " + str(max_rows + 1)

    with timer("open connection"):
        conn = get_marketplace_connection()

    try:
        cur = conn.cursor()

        with timer("set timeout"):
            cur.execute("set local statement_timeout=5000")

        with timer("run query"):
            cur.execute(wrapped)
        with timer("fetch rows"):
            rows = cur.fetchall()
        columns = [col[0] for col in cur.description]

        cut = len(rows) > max_rows
        return {"ok": True, "columns": columns, "rows": rows[:max_rows], "cut": cut}
    except Exception as e:
        # the AI gets this message and can fix its query and try again
        return {"ok": False, "error": str(e)}

    finally:
        # i always close, even if the query failed
        with timer("close connection"):
            conn.close()
