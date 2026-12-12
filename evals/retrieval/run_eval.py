# tests if search finds the right document for 30 farmer questions
# no AI judge needed..every question already says which document should answer it
# run from the project root:  python -m evals.retrieval.run_eval

import os
import csv
import datetime

from app.rag.search import search_knowledge, embed_question, meaning_search, keyword_search, CANDIDATES
from app.db.connection import get_farm_connection

QUESTIONS_FILE = "evals/retrieval/questions.csv"
RESULTS_FOLDER = "evals/retrieval/results"
LOOK_AT = 10    # the test looks at the top 10, so i can see if the right doc was 4th or 5th


def main():
    questions = load_questions(QUESTIONS_FILE)
    results = []

    # 2 kinds of input x 3 ways of searching
    # "question" is what the farmer said, "search_query" is the english search the AI would write
    for query_column in ["question", "search_query"]:
        for method in ["hybrid", "meaning", "keyword"]:
            for q in questions:
                ranked_docs = run_search(q[query_column], method)
                results.append(score_one(q, query_column, method, ranked_docs))

    print_summary(results)
    print_out_of_scope(results)
    save_results(results)


def load_questions(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run_search(text, method):
    # gives back the document name of each of the top 10 chunks, in order
    # chunk ids look like "lumpy_skin_disease__002", the part before __ is the document
    if method == "hybrid":
        ids = [c["id"] for c in search_knowledge(text, top_k=LOOK_AT)]
    else:
        conn = get_farm_connection()
        if method == "meaning":
            ids = meaning_search(conn, embed_question(text), CANDIDATES)
        else:
            ids = keyword_search(conn, text, CANDIDATES)
        conn.close()
        ids = [chunk_id for chunk_id, _ in ids][:LOOK_AT]
        
    return [chunk_id.split("__")[0] for chunk_id in ids]


def score_one(q, query_column, method, ranked_docs):
    # rank = position of the first chunk from any expected document, 0 if none in the top 10
    expected = q["expected_docs"].split("|")
    rank = 0
    for position, doc in enumerate(ranked_docs, start=1):
        if doc in expected:
            rank = position
            break

    return {"id": q["id"], "language": q["language"], "type": q["type"],
            "input": query_column, "method": method,
            "expected": q["expected_docs"], "rank": rank,
            "top3": " | ".join(ranked_docs[:3])}


def print_summary(results):
    # out of scope questions have no right document, so they are not in these numbers
    print("\n                         hit@1  hit@3  hit@5  hit@10   MRR")
    for query_column in ["question", "search_query"]:
        for method in ["hybrid", "meaning", "keyword"]:
            rows = [r for r in results
                    if r["input"] == query_column and r["method"] == method and r["expected"] != "none"]
            print(f"{query_column:12} {method:8}   " + metrics_line(rows))

    # by language, only for the setup the agent will really use: english query + hybrid
    print("\nhybrid + english query, by language")
    real_setup = [r for r in results
                  if r["input"] == "search_query" and r["method"] == "hybrid" and r["expected"] != "none"]
    for language in sorted(set(r["language"] for r in real_setup)):
        rows = [r for r in real_setup if r["language"] == language]
        print(f"  {language:26} ({len(rows):2})  " + metrics_line(rows))


def metrics_line(rows):
    # hit@k = how often the right doc is in the top k
    # MRR = 1 if it's 1st, 1/2 if 2nd, 1/3 if 3rd ... 0 if missing, averaged
    def hit(k):
        return sum(1 for r in rows if 0 < r["rank"] <= k) / len(rows)

    mrr = sum(1 / r["rank"] for r in rows if r["rank"] > 0) / len(rows)
    return f"{hit(1):5.0%}  {hit(3):5.0%}  {hit(5):5.0%}  {hit(10):5.0%}   {mrr:.2f}"


def print_out_of_scope(results):
    # for tractor, goats and weather the right answer is nothing
    # i print what came on top so i can see what the "i don't know" check will have to catch
    print("\nout of scope questions, hybrid + english query, what came back")
    for r in results:
        if r["expected"] == "none" and r["input"] == "search_query" and r["method"] == "hybrid":
            print(f"  Q{r['id']}: {r['top3']}")


def save_results(results):
    # one file per run, named by date, so i can compare before and after a change
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    path = f"{RESULTS_FOLDER}/{datetime.date.today()}_hybrid_rrf.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print("\nsaved to", path)


if __name__ == "__main__":
    main()