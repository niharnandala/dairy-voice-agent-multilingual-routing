# puts the embedded chunks into neon, in the knowledge_chunks table
# input: processed/embedded_chunks.jsonl
# the table itself is made by db/knowledge/01_knowledge_chunks.sql, this only fills it

import os
import json
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

EMBEDDED_FILE = "data/knowledge/processed/embedded_chunks.jsonl"


def main():
    chunks = load_chunks(EMBEDDED_FILE)
    conn = get_admin_connection()

    replace_all_chunks(conn, chunks)
    check_count(conn, len(chunks))

    conn.close()


def load_chunks(path):
    # one chunk per line..same as in embed_chunks
    chunks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))
    return chunks


def get_admin_connection():
    # the owner login can write, so it lives only here in the pipeline
    # the agent in app/ never gets it, it only has the read only login
    url = os.getenv("DATABASE_URL_ADMIN")
    if not url:
        raise RuntimeError("DATABASE_URL_ADMIN is missing in my .env file")
    return psycopg2.connect(url)


def to_vector_text(numbers):
    # pgvector takes a vector written like "[0.02,-0.05,...]"
    return "[" + ",".join(str(x) for x in numbers) + "]"


def replace_all_chunks(conn, chunks):
    # delete the old chunks and put in the new ones, both in one go
    # so if something breaks halfway, postgres undoes it all and the old data stays
    rows = [(c["id"], c["doc"], c["title"], c["heading"], c["text"], to_vector_text(c["embedding"]))
            for c in chunks]

    with conn:                         # one transaction..commits at the end, or undoes on error
        with conn.cursor() as cur:
            cur.execute("delete from knowledge_chunks")
            execute_values(
                cur,
                "insert into knowledge_chunks (id, doc, title, heading, text, embedding) values %s",
                rows,
                template="(%s, %s, %s, %s, %s, %s::vector)",
            )


def check_count(conn, expected):
    # count what actually landed in neon, not what i think i sent
    with conn.cursor() as cur:
        cur.execute("select count(*), count(distinct doc) from knowledge_chunks")
        rows, docs = cur.fetchone()

    print("rows in neon:", rows, "| expected:", expected)
    print("documents:", docs)                     # should be 19
    if rows != expected:
        print("COUNT MISMATCH, something did not load")


if __name__ == "__main__":
    main()