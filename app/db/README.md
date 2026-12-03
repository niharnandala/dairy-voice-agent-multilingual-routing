# db

`connection.py` is the only place in the whole project that opens a database connection.

I did this so the connection strings stay in `.env` and never end up in code or on GitHub. There are 2 connections, one for the farm records (`farm_agent_ro` login) and one for the marketplace (`market_place_ro` login). Both logins can only read.

If a key is missing in `.env`, it stops with a clear error instead of failing somewhere random later.
