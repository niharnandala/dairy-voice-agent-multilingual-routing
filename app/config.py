# settings i change in one place instead of hunting through scripts

# the model the agent uses (chosen in the 120b vs 20b test, see evals/sql_agent/results)
AGENT_MODEL = "openai/gpt-oss-120b"

# the sample data ends on 25 Nov 2026, so the demo pretends today is 26 Nov 2026
DEMO_TODAY = "2026-11-26"

# the most rows one query can return before i cut it
MAX_ROWS = 200

# embedding model for the knowledge search (runs on my laptop)
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
