# evals/sql_agent/run_eval.py
# sends the 50 test questions to the AI, runs the SQL it writes,
# compares it with my expected answer, prints a score and the timings, and saves the run.
#
# run:  python -m evals.sql_agent.run_eval <model> <key name in .env>
# e.g.  python -m evals.sql_agent.run_eval openai/gpt-oss-120b GROQ_API_KEY_1
#       python -m evals.sql_agent.run_eval openai/gpt-oss-20b GROQ_API_KEY_2

import os, sys, csv, json, time
from decimal import Decimal
from dotenv import load_dotenv
import groq
from groq import Groq

from app.tools.farm_db import run_query
from app.agent.prompts import PROMPT
from app import config

load_dotenv()

MODEL = sys.argv[1] if len(sys.argv) > 1 else config.AGENT_MODEL
KEY_NAME = sys.argv[2] if len(sys.argv) > 2 else "GROQ_API_KEY_1"
client = Groq(api_key=os.getenv(KEY_NAME))

tools = [{
    "type": "function",
    "function": {
        "name": "query_database",
        "description": (
            "Fetch the farmer's own farm records. Use it when the answer needs farm data. "
            "Do not use it for greetings or small talk. Read-only SELECT only. "
            "The result is limited to 200 rows and the system says if it was cut."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": (
                        "Exactly ONE PostgreSQL SELECT statement. Joins, subqueries and WITH are allowed. "
                        "Do sums, counts and averages inside the query."
                    ),
                }
            },
            "required": ["sql"],
        },
    },
}]


# ---------- the AI call ----------

def ask(question):
    # one AI call.
    # rate limit       -> wait 20s and try again
    # broken tool call -> try once more, then give up on this question
    # returns (answer, seconds), or (None, seconds) if the AI kept writing broken tool calls
    broken = 0
    for attempt in range(6):
        t = time.time()
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "system", "content": PROMPT},
                          {"role": "user", "content": question}],
                tools=tools, tool_choice="auto", temperature=0)
            return resp, round(time.time() - t, 1)
        except groq.RateLimitError:
            print("   rate limit, waiting 20s...")
            time.sleep(20)
        except groq.BadRequestError as e:
            broken += 1
            print("   AI wrote a broken tool call:", str(e)[:150])
            if broken >= 2:
                return None, round(time.time() - t, 1)
        except groq.RateLimitError as e:
            print("   rate limit:", str(e)[:250])
            time.sleep(20)            
    raise RuntimeError("still rate limited after 6 tries")


# ---------- helpers to compare answers ----------

def clean(v):
    # numbers rounded to 1 decimal, text in lowercase, so they can be compared
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 1)
    return str(v).strip().lower()

def first_column(rows):
    return set(clean(r[0]) for r in rows if r[0] is not None)

def all_values(rows):
    return set(clean(v) for r in rows for v in r if v is not None)

def compare(check, gold_rows, agent_rows):
    # True if the agent's rows match what we expected
    if not gold_rows:
        return len(agent_rows) == 0
    if check == "number":
        want = clean(gold_rows[0][0])
        return any(isinstance(v, float) and abs(v - want) <= 0.15 for v in all_values(agent_rows))
    if check == "exact":
        return all_values(gold_rows) <= all_values(agent_rows)
    if check == "overlap3":
        return len(first_column(gold_rows) & all_values(agent_rows)) >= 3
    return first_column(gold_rows) <= all_values(agent_rows)   # contains


# ---------- run the test ----------

questions = list(csv.DictReader(open("evals/sql_agent/questions.csv", encoding="utf-8-sig")))
print("model:", MODEL, "| key:", KEY_NAME, "| prompt length:", len(PROMPT), "| questions:", len(questions))

results = []
passed = failed = review = broken_calls = 0

for q in questions:
    start = time.time()
    print("\n" + q["id"], "|", q["language"], "|", q["question"])

    # ask the AI (one question at a time, no memory)
    resp, ai_seconds = ask(q["question"])

    # the AI could not write a valid tool call: count it and move on
    if resp is None:
        broken_calls += 1
        if q["group"] == "edge" or q["check_type"] in ("review", "behavior"):
            status = "REVIEW"
            review += 1
        else:
            status = "FAIL"
            failed += 1
        print("   ->", status, "| broken tool call")
        results.append({
            "id": q["id"], "language": q["language"], "category": q["category"],
            "question": q["question"], "status": status,
            "seconds": ai_seconds, "ai_seconds": ai_seconds, "db_seconds": 0,
            "prompt_tokens": 0, "cached_tokens": 0,
            "ai_sql": "", "ai_reply": "", "error": "broken tool call",
        })
        time.sleep(2.2)
        continue

    msg = resp.choices[0].message
    reply = msg.content or ""

    # how much of the prompt came from groq's cache
    details = resp.usage.prompt_tokens_details if resp.usage else None
    cached = getattr(details, "cached_tokens", 0) if details else 0
    prompt_tokens = resp.usage.prompt_tokens if resp.usage else 0
    print("   tokens:", prompt_tokens, "| cached:", cached)

    # collect every sql the AI wrote (it may make more than one tool call)
    sqls = []
    for call in (msg.tool_calls or []):
        try:
            sqls.append(json.loads(call.function.arguments).get("sql", ""))
        except Exception:
            pass

    if sqls:
        for s in sqls:
            print("   AI sql:", s)
    else:
        print("   AI did not call the tool. It said:", reply)

    # run all the AI's queries and put their rows together (this is the timed database part)
    agent_rows, agent_error = [], ""
    t2 = time.time()
    for s in sqls:
        out = run_query(s, q["farmer_id"])
        if out["ok"]:
            agent_rows += out["rows"]
        else:
            agent_error = out["error"]
    db_seconds = round(time.time() - t2, 1)

    # edge cases and vague ones: no auto check, a human reads them
    if q["group"] == "edge" or q["check_type"] in ("review", "behavior"):
        status = "REVIEW"
        print("   expected:", q["expected_behavior"])
        review += 1
    else:
        gold = run_query(q["gold_sql"], q["farmer_id"])
        gold_rows = gold["rows"] if gold["ok"] else []

        # for rankings, only the first rows count (what the farmer would hear)
        if q.get("top_n"):
            agent_rows = agent_rows[:int(q["top_n"])]

        print("   expected:", gold_rows[:5])
        print("   actual  :", agent_rows[:5] if sqls and not agent_error else (agent_error or "no sql"))

        if sqls and not agent_error and compare(q["check_type"], gold_rows, agent_rows):
            status = "PASS"
            passed += 1
        else:
            status = "FAIL"
            failed += 1

    seconds = round(time.time() - start, 1)
    print("   ->", status, "| total", seconds, "s | ai", ai_seconds, "s | db", db_seconds, "s")

    results.append({
        "id": q["id"], "language": q["language"], "category": q["category"],
        "question": q["question"], "status": status,
        "seconds": seconds, "ai_seconds": ai_seconds, "db_seconds": db_seconds,
        "prompt_tokens": prompt_tokens, "cached_tokens": cached,
        "ai_sql": " ;; ".join(sqls), "ai_reply": reply, "error": agent_error,
    })

    time.sleep(2.2)   # small pause between questions; the retry handles rate limits


# ---------- final score ----------

n = len(results)
print("\n==============================")
print("model:", MODEL)
print("PASS:", passed, " FAIL:", failed, " REVIEW (check by hand):", review)
if passed + failed:
    print("score:", round(100 * passed / (passed + failed)), "%")
print("broken tool calls:", broken_calls, "of", n)
print("avg seconds per question:", round(sum(r["seconds"] for r in results) / n, 1))
print("avg ai seconds:", round(sum(r["ai_seconds"] for r in results) / n, 1))
print("avg db seconds:", round(sum(r["db_seconds"] for r in results) / n, 1))
total_prompt = sum(r["prompt_tokens"] for r in results)
if total_prompt:
    print("cache hit rate:", round(100 * sum(r["cached_tokens"] for r in results) / total_prompt), "%")

# save this run, named after the model, so runs can be compared later
name = "evals/sql_agent/results/" + time.strftime("%Y-%m-%d") + "_" + MODEL.replace("/", "_") + ".csv"
with open(name, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    w.writeheader()
    w.writerows(results)
print("saved:", name)