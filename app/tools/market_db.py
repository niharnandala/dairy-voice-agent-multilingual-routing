from app.db.connection import get_marketplace_connection
from app.tools.farm_db import check_sql


def run_market_query(sql,max_rows=200):
    ok,reason = check_sql(sql)
    if not ok:
        return{"ok":False,"error":reason}
    
    clean = sql.strip().rstrip(";")
    wrapped = "select * from (" + clean + ") as q limit " + str(max_rows + 1)
    conn=get_marketplace_connection()

    try:
        cur=conn.cursor()

        cur.execute("set local statement_timeout=5000")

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







