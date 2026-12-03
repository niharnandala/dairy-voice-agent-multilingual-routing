from app.tools.farm_db import check_sql

# each line is a query and what I expect, True means it should be allowed

from app.tools.farm_db import check_sql

# each line is a query and what I expect, True means it should be allowed
cases = [
    ("select * from cows", True),
    ("SELECT count(*) FROM cows;", True),
    ("with a as (select 1 as x) select * from a", True),
    ("select set_config('app.farmer_id', 'FM003', true)", False),
    ("delete from cows", False),
    ("select 1; select 2", False),
    ("select * from cows -- hello", False),
    ("select * into backup from cows", False),
    ("select pg_sleep(10)", False),
    ("update cows set name = 'x'", False),
]
count = 0
for sql, expected in cases:
    ok, reason = check_sql(sql)
    if ok == expected:
        count += 1
        status = "Pass"
    
    print(status, "|", sql, "|", reason)
    print(count, "of", len(cases), "tests passed")