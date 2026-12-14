# hybrid search over the knowledge chunks in neon
# meaning search + keyword search..merged by score, 80% meaning and 20% keyword..best 3 go to the AI
# why 80/20 and not rrf: on my 300 question test rrf lost to meaning search alone,
# 80/20 was picked on half the questions and still came out best on the other half

from sentence_transformers import SentenceTransformer

from app import config
from app.db.connection import get_farm_connection
from app.timing import timer

CANDIDATES = 20       # how many chunks each search hands to the merge
TOP_K = 3             # how many chunks finally go to the AI, the test can ask for more
MEANING_WEIGHT = 0.8  # 80% meaning, the other 20% keyword

# bge wants this in front of questions (never in front of chunks) when searching
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

# loading the model takes a couple of seconds..so i load it once when the app starts
# not on every question, otherwise every farmer's call would wait for it
model = SentenceTransformer(config.EMBEDDING_MODEL)


def search_knowledge(question, top_k=TOP_K):
    with timer("open connection"):
        conn = get_farm_connection()

    with timer("embed question"):
        question_vector = embed_question(question)
    with timer("meaning search"):
        meaning_results = meaning_search(conn, question_vector, CANDIDATES)   # closest in meaning
    with timer("keyword search"):
        keyword_results = keyword_search(conn, question, CANDIDATES)          # sharing exact words

    # merge both lists by score..then keep only the best top_k
    with timer("merge scores"):
        best_ids = merge_by_score(meaning_results, keyword_results, MEANING_WEIGHT)[:top_k]
    with timer("fetch chunks"):
        chunks = fetch_chunks(conn, best_ids)

    # i keep how close each chunk was in meaning, the "i don't know" check will need it
    similarity = dict(meaning_results)
    for chunk in chunks:
        chunk["similarity"] = round(similarity.get(chunk["id"], 0), 3)

    with timer("close connection"):
        conn.close()
    return chunks


def embed_question(question):
    # same model and same normalize as the chunks..only the instruction is extra
    query = QUERY_INSTRUCTION + question
    return model.encode(query, normalize_embeddings=True).tolist()


def meaning_search(conn, question_vector, limit):
    # pgvector takes a vector written like "[0.02,-0.05,...]"
    vector_text = "[" + ",".join(str(x) for x in question_vector) + "]"

    # <=> is cosine distance, small means close in meaning
    # 1 - distance turns it into similarity, so here bigger means closer
    with conn.cursor() as cur:
        cur.execute(
            """select id, 1 - (embedding <=> %s::vector) as similarity
               from knowledge_chunks
               order by embedding <=> %s::vector
               limit %s""",
            (vector_text, vector_text, limit),
        )
        # rows come back like [("lumpy_skin_disease__002", 0.81), ...], closest first
        return cur.fetchall()


def keyword_search(conn, question, limit):
    # plainto_tsquery cuts the question into word roots and joins them with AND (&)
    # AND means every word must be in the chunk..too strict for a real question
    # so i swap & for | (OR), now a chunk needs any of the words and more matches rank higher
    # id at the end breaks ties the same way every time, otherwise postgres picks any order
    sql = """
        select id, ts_rank(search, q) as rank
        from knowledge_chunks,
             to_tsquery('english', replace(plainto_tsquery('english', %s)::text, ' & ', ' | ')) as q
        where search @@ q
        order by rank desc, id
        limit %s
    """
    with conn.cursor() as cur:
        cur.execute(sql, (question, limit))
        # rows come back like [("lumpy_skin_disease__001", 0.50), ...], best first
        return cur.fetchall()


def merge_by_score(meaning_results, keyword_results, meaning_weight):
    # the 2 searches score on different scales (similarity around 0.8, keyword rank around 0.1)
    # so first i squeeze each list into 0 to 1, then 80% meaning + 20% keyword
    # a chunk missing from one list just gets 0 from that list
    meaning = rescale(meaning_results)
    keyword = rescale(keyword_results)

    combined = {}
    for chunk_id in set(meaning) | set(keyword):
        combined[chunk_id] = (meaning_weight * meaning.get(chunk_id, 0)
                              + (1 - meaning_weight) * keyword.get(chunk_id, 0))

    # highest total first
    return sorted(combined, key=combined.get, reverse=True)


def rescale(results):
    # the best score in the list becomes 1, the worst becomes 0, the rest in between
    if not results:
        return {}
    scores = [score for _, score in results]
    low, high = min(scores), max(scores)
    if high == low:
        # every score is the same, nothing to tell them apart
        return {chunk_id: 1.0 for chunk_id, _ in results}
    return {chunk_id: (score - low) / (high - low) for chunk_id, score in results}


def fetch_chunks(conn, ids):
    # get the full rows for the winners, then put them back in the ranked order
    # because postgres gives rows back in its own order, not the order of my id list
    if not ids:
        return []

    with conn.cursor() as cur:
        cur.execute(
            "select id, doc, title, heading, text from knowledge_chunks where id = any(%s)",
            (ids,),
        )
        rows = cur.fetchall()

    by_id = {}
    for row in rows:
        by_id[row[0]] = {"id": row[0], "doc": row[1], "title": row[2], "heading": row[3], "text": row[4]}

    return [by_id[chunk_id] for chunk_id in ids]