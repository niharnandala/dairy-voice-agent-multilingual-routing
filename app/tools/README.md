# tools

These are the functions the AI is allowed to call.

`farm_db.py` is the door to the farm records. The AI writes the SQL, but it never touches the database directly. First `check_sql` blocks anything that is not a single read query (no delete, no update, no set_config, no comments). Then `run_query` runs it with the read only login, sets the farmer id for row security, adds a 5 second timeout and cuts the result at 200 rows.

So even if the AI writes something bad, it can only ever read one farmer's own data.
