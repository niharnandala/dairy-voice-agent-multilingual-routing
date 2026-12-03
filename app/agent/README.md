# agent

`prompts.py` has the full instructions I give the AI (gpt-oss-120b on Groq).

It tells the AI who it is, what to do when rules clash (safety first, then scope), how to read village words and spoken numbers, which tables exist and what the columns mean, and some example questions with the right SQL.

I didn't write this in one go. I changed it after every test round in `evals/sql_agent`, so if you change something here, run that test again and check the score didn't drop.
