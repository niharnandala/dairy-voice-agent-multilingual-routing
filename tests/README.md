# tests

Small checks that the safety parts actually work.

- `test_check_sql.py` throws good and bad queries at `check_sql` and makes sure the bad ones are blocked. No database needed.
- `test_run_query.py` runs real queries with the read only login. It checks that each farmer only sees his own cows, asking for another farmer gives 0, and set_config and delete are refused. Needs `.env` with the agent login.
- `isolation_test.sql` is the same idea, written as plain SQL to run in the database directly.

Run from the project root, for example `python -m tests.test_check_sql`.
