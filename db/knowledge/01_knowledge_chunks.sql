-- the knowledge chunks the agent searches for general farming questions
-- one row per chunk, filled by pipelines/knowledge_ingestion/load_to_neon.py

-- pgvector adds the "vector" column type, neon has it, i just switch it on
create extension if not exists vector;

create table if not exists knowledge_chunks (
    id         text primary key,      -- "lumpy_skin_disease__002", same id as in the jsonl
    doc        text not null,         -- file name, used by my retrieval test
    title      text not null,         -- real document title, the agent can say where advice came from
    heading    text not null,         -- which section of that document
    text       text not null,         -- the chunk itself, what the AI reads
    embedding  vector(384) not null,  -- bge-small numbers, for meaning search

    -- keyword search column, postgres fills it by itself from title, heading and text
    -- so exact words like "FMD", "1962" or "Murrah" can be found even when meaning search misses
    search     tsvector generated always as (
                   to_tsvector('english', title || ' ' || heading || ' ' || text)
               ) stored
);

-- makes keyword search fast, without it postgres reads every row's text each time
create index if not exists knowledge_chunks_search on knowledge_chunks using gin (search);

-- no index on embedding on purpose, 628 rows are compared in milliseconds without one

-- the agent only reads knowledge, same read only login as the farm records
-- no row security here, because knowledge is the same for every farmer
grant select on knowledge_chunks to farm_agent_ro;