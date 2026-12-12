# i test search on 300 questions using my real neon database
# half A: i find which mix of meaning and keyword works best
# half B: i check that mix against rrf, meaning only and keyword only, on questions it never saw
# run:  python -m evals.retrieval.run_eval_300

import os
import csv
import datetime

from app.rag.search import embed_question, meaning_search, keyword_search, merge_by_score, CANDIDATES
from app.db.connection import get_farm_connection

QUESTIONS_FILE = "evals/retrieval/questions_300.csv"
RESULTS_FOLDER = "evals/retrieval/results"
LOOK_AT = 10
WEIGHTS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]   # how much meaning counts..the rest is keyword


def main():
    questions = load_questions(QUESTIONS_FILE)

    # i open 1 connection and use it for everything..opening a new one every time takes 3 s
    conn = get_farm_connection()
    results = []
    for number, q in enumerate(questions, start=1):
        print(f"question {number} of {len(questions)}", end="\r")
        results.extend(test_one(conn, q))
    conn.close()

    best_weight = pick_weight_on_half_a(results)
    print_report(results, best_weight)
    print_threshold(results)
    save_results(results)


def load_questions(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_one(conn, q):
    # i search only once..then i make every method from the same 2 lists
    meaning_results = meaning_search(conn, embed_question(q["query"]), CANDIDATES)
    keyword_results = keyword_search(conn, q["query"], CANDIDATES)

    ranked = {
        "rrf": merge_by_rank([meaning_results, keyword_results]),
        "meaning": [chunk_id for chunk_id, _ in meaning_results],
        "keyword": [chunk_id for chunk_id, _ in keyword_results],
    }
    for weight in WEIGHTS:
        ranked[f"hybrid_{weight}"] = merge_by_score(meaning_results, keyword_results, weight)

    best_similarity = meaning_results[0][1] if meaning_results else 0

    rows = []
    for method, ids in ranked.items():
        ids = ids[:LOOK_AT]
        rows.append({"id": q["id"], "type": q["type"], "split": q["split"], "query": q["query"],
                     "expected": q["expected_docs"], "method": method,
                     "rank": find_rank(ids, q["expected_docs"]),
                     "best_similarity": round(best_similarity, 3),
                     "top3": " | ".join(ids[:3])})
    return rows


def merge_by_rank(result_lists):
    # my old rrf..i keep it here only to compare
    scores = {}
    for results in result_lists:
        for position, (chunk_id, _) in enumerate(results, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (60 + position)
    return sorted(scores, key=scores.get, reverse=True)


def find_rank(ids, expected_docs):
    # i check at which place the right document first comes..0 if it's not in the top 10
    # "lumpy_skin_disease__002" → the document is the part before __
    expected = expected_docs.split("|")
    for position, chunk_id in enumerate(ids, start=1):
        if chunk_id.split("__")[0] in expected:
            return position
    return 0


def in_scope(results, method, split=None):
    return [r for r in results
            if r["method"] == method and r["type"] != "out_of_scope"
            and (split is None or r["split"] == split)]


def mrr(rows):
    return sum(1 / r["rank"] for r in rows if r["rank"] > 0) / len(rows)


def pick_weight_on_half_a(results):
    # i choose the mix only on half A..so half B is a real test of it
    print("\npicking the mix on half A (MRR)")
    best_weight, best_score = None, -1
    for weight in WEIGHTS:
        score = mrr(in_scope(results, f"hybrid_{weight}", "A"))
        print(f"  {int(weight * 100)}% meaning / {int(round((1 - weight) * 100))}% keyword   {score:.3f}")
        if score > best_score:
            best_weight, best_score = weight, score
    print(f"  picked: {int(best_weight * 100)}% meaning")
    return best_weight


def print_report(results, best_weight):
    winner = f"hybrid_{best_weight}"
    methods = [winner, "rrf", "meaning", "keyword"]
    groups = [("half B, the real test", "B", None),
              ("all questions", None, None),
              ("normal questions", None, "paraphrase"),
              ("exact words like FMD, KCC", None, "exact_term")]

    for title, split, qtype in groups:
        print(f"\n{title}")
        print("                       hit@1  hit@3  hit@10   MRR")
        for method in methods:
            rows = in_scope(results, method, split)
            if qtype:
                rows = [r for r in rows if r["type"] == qtype]
            print(f"  {method:12} ({len(rows):3})  " + metrics_line(rows))


def metrics_line(rows):
    # hit@3 = right document in the top 3..MRR = 1st place gets 1, 2nd gets 1/2, not found gets 0
    def hit(k):
        return sum(1 for r in rows if 0 < r["rank"] <= k) / len(rows)

    return f"{hit(1):5.0%}  {hit(3):5.0%}  {hit(10):5.0%}   {mrr(rows):.3f}"


def print_threshold(results):
    # for "i don't know"..i check how many real questions a cut would wrongly say no to
    # and how many off topic ones it would stop
    rows = [r for r in results if r["method"] == "meaning"]
    real = [r["best_similarity"] for r in rows if r["type"] != "out_of_scope"]
    off_topic = [r["best_similarity"] for r in rows if r["type"] == "out_of_scope"]

    print("\n\"i don't know\" cut on best similarity")
    for cut in [0.60, 0.62, 0.65, 0.68, 0.70]:
        refused = sum(1 for s in real if s < cut)
        caught = sum(1 for s in off_topic if s < cut)
        print(f"  below {cut:.2f}: real questions refused {refused}/{len(real)}, "
              f"off topic stopped {caught}/{len(off_topic)}")


def save_results(results):
    # i save 1 file per run with the date..so i can compare later
    os.makedirs(RESULTS_FOLDER, exist_ok=True)
    path = f"{RESULTS_FOLDER}/{datetime.date.today()}_300q_neon.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print("\nsaved to", path)


if __name__ == "__main__":
    main()