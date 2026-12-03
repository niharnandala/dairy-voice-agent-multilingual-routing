# use farm-agent-ro to run queries to test it wther its actually working as expected
from app.tools.farm_db import run_query

# 1 and 2, the farmer id decides what I see
print("FM001 cows ->", run_query("select count(*) from cows", "FM001"))
print("FM003 cows ->", run_query("select count(*) from cows", "FM003"))

# 3, FM001 call asking for FM003's cows, I expect 0
print("other farmer ->", run_query("select count(*) from cows where farmer_id = 'FM003'", "FM001"))

# 4, switching the farmer inside the query must be refused
print("switch ->", run_query("select set_config('app.farmer_id', 'FM003', true)", "FM001"))

# 5, a delete must be refused
print("delete ->", run_query("delete from cows", "FM001"))

# 6, a big result gets cut at 200 rows
result = run_query("select * from milk_records", "FM003")
print("big ->", len(result["rows"]), "rows, cut =", result["cut"])