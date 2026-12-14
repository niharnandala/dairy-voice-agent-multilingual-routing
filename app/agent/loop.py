import time
FILE_START = time.perf_counter()          # i start the clock before anything else loads

import os
import json

t = time.perf_counter()
from groq import Groq
from dotenv import load_dotenv
from app.config import AGENT_MODEL
from app.tools.farm_db import run_query
from app.tools.market_db import run_market_query
from app.agent.prompts import PROMPT
from app.timing import steps, timer, add
IMPORTS_TIME = time.perf_counter() - t

t = time.perf_counter()
from app.rag.search import search_knowledge   # this loads the embedding model, so i time it alone
RAG_LOAD_TIME = time.perf_counter() - t

t = time.perf_counter()
load_dotenv()
DOTENV_TIME = time.perf_counter() - t

# for now i fix the farmer here..later it comes from the phone number
farmer_id = "FM001"

MAX_ROUNDS = 5   # i stop after 5 tool rounds so a confused ai can't loop forever

t = time.perf_counter()
client = Groq(api_key=os.getenv("GROQ_API_KEY_2"))
CLIENT_TIME = time.perf_counter() - t


FARM_TOOL = {
    "type": "function",
    "function": {
        "name": "query_farmer_database",
        "description": (
            "run a sql select on this farmer's own records. "
            "tables: farmers, cows (status is active, sold or dead), milk_records, "
            "breeding_records, vaccinations, health_records. "
            "not for prices, use the market tool for that."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "one postgres select query that you write"
                }
            },
            "required": ["sql"]
        }
    }
}


SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_dairy_knowledge",
        "description": (
            "search dairy guides for general know-how: breeds, feeding, fodder, "
            "diseases and their signs, vaccination schedules, milk hygiene, housing, "
            "and government schemes like KCC, NLM and livestock insurance. "
            "not for this farmer's own records, and not for prices."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "a short search query in english, rewritten from the farmer's question, "
                        "e.g. 'lumpy skin disease symptoms in cattle'"
                    )
                }
            },
            "required": ["query"]
        }
    }
}


MARKET_TOOL = {
    "type": "function",
    "function": {
        "name": "query_market_database",
        "description": (
            "run a sql select on past cattle and buffalo sales from many farmers, "
            "to answer price questions like what a breed sells for, or which market pays more. "
            "table: cattle_sales(sale_id, species ['cattle' or 'buffalo'], breed, age_years, "
            "lactation_number, milk_per_day_litres, is_pregnant, months_pregnant, "
            "district, state, market, sale_date, price_inr). "
            "use the median for a typical price and always count how many sales it is based on. "
            "not for this farmer's own cows, and not for milk prices."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "one postgres select query on cattle_sales that you write"
                }
            },
            "required": ["sql"]
        }
    }
}


# i always send the tools in this same order..a different order would break groq's cache
TOOLS = [FARM_TOOL, SEARCH_TOOL, MARKET_TOOL]


def ask_ai(question, history):

    # prompt on top, then the old chat, then the new question at the bottom
    with timer("build messages"):
        messages = (
            [{"role": "system", "content": PROMPT}]
            + history
            + [{"role": "user", "content": question}]
        )

    for round_number in range(1, MAX_ROUNDS + 1):

        # i time the ai myself so i can put the token counts in the label
        t = time.perf_counter()
        response = client.chat.completions.create(
            model=AGENT_MODEL,
            messages=messages,
            tools=TOOLS,
            reasoning_effort="low"      # i want short thinking for voice..less tokens, faster
        )
        ai_time = time.perf_counter() - t

        usage = response.usage

        # how many of the input tokens groq reused from its cache..those don't count against my limit
        details = getattr(usage, "prompt_tokens_details", None)
        cached = getattr(details, "cached_tokens", 0) or 0

        # queue_time = how long my request waited at groq before the ai even started
        queue = getattr(usage, "queue_time", 0) or 0

        add(f"round {round_number} ai reply ({usage.prompt_tokens} in, {cached} cached, "
            f"{usage.completion_tokens} out, queue {queue:.2f}s)",
            ai_time)

        message = response.choices[0].message

        # no tool wanted..it has the answer, so i'm done
        if not message.tool_calls:
            return message.content

        # 1. i add the ai's own tool call, so it remembers it asked
        with timer(f"round {round_number} save ai's tool call"):
            messages.append({
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in message.tool_calls
                ]
            })

        # 2. i run each tool and add its result with the same ticket id
        for tool_call in message.tool_calls:
            name = tool_call.function.name
            with timer(f"round {round_number} read tool args"):
                args = json.loads(tool_call.function.arguments)
            print("ai wants:", name, args)

            # inner steps (connect, query, close) show up indented under this line
            with timer(f"round {round_number} tool: {name}"):
                result = choose_tool(name, args)
            print("tool gave:", result)

            with timer(f"round {round_number} save tool result"):
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, default=str)
                })

        # now the loop goes up and asks the ai again, with the results in

    return "sorry, i couldn't work that out. can you ask it another way?"


def choose_tool(name, args):
    # i match the name the ai sends, not my python variable name
    # farmer_id comes from my code, not the ai
    if name == "query_farmer_database":
        return run_query(args["sql"], farmer_id)
    elif name == "search_dairy_knowledge":
        return search_knowledge(args["query"])
    elif name == "query_market_database":
        return run_market_query(args["sql"])     # no farmer_id..market is everyone's sales

    return {"ok": False, "error": "no tool called " + name}


def print_startup_report():
    print("\n----- startup -----")
    print(f"  imports               {IMPORTS_TIME:6.2f}s")
    print(f"  rag model load        {RAG_LOAD_TIME:6.2f}s")
    print(f"  load .env             {DOTENV_TIME:6.3f}s")
    print(f"  groq client           {CLIENT_TIME:6.3f}s")
    print(f"  ready after           {time.perf_counter() - FILE_START:6.2f}s since file started")
    print("-------------------\n")


def print_question_report(total):
    # every step, indented under its tool, then the totals
    print("\n----- timings for this question -----")
    for label, seconds, depth in steps:
        name = "  " * (depth + 1) + label
        print(f"{name:80} {seconds:7.3f}s")

    top = [(label, s) for label, s, depth in steps if depth == 0]
    ai_total = sum(s for label, s in top if "ai reply" in label)
    tool_total = sum(s for label, s in top if "tool:" in label)
    connect_total = sum(s for label, s, depth in steps if "connection"