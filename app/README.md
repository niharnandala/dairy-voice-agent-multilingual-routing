# app

This is the part that actually runs when a farmer talks to the agent. Everything here is online code, so it has to be fast and safe.

- `config.py` keeps the settings I change in one place, like which model I use and the demo date.
- `agent/` has the prompt that tells the AI how to behave.
- `tools/` has the things the AI is allowed to call, like reading farm records.
- `db/` is the only place that opens a database connection.
- `rag/` will have the knowledge search.

The offline work, like reading PDFs and building the knowledge base, is not here. That lives in `pipelines/`, because I don't want slow batch jobs mixed with the code that answers the farmer.
