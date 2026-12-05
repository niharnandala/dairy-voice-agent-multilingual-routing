<p align="center">
  <img src="assets/readme/hero.svg" alt="Dairy Voice Agent, a farmer asks about his cows in Telugu, Hindi, Hinglish or English" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-building-E3A72F?style=for-the-badge" alt="status building">
  <img src="https://img.shields.io/badge/AI-gpt--oss--120b%20on%20Groq-1E4D3A?style=for-the-badge" alt="gpt-oss-120b on Groq">
  <img src="https://img.shields.io/badge/data-Neon%20Postgres%20%2B%20pgvector-3E8E5E?style=for-the-badge" alt="Neon Postgres and pgvector">
  <img src="https://img.shields.io/badge/languages-4-C9553C?style=for-the-badge" alt="4 languages">
</p>

<p align="center">
  Built by Nihar Nandala · <a href="https://niharnandala.github.io/dairy-voice-agent-multilingual-routing/"><b>see the page →</b></a>
</p>

---

## 1 call, start to end

<p align="center">
  <img src="assets/readme/call_flow.svg" alt="the farmer speaks, speech to text, emergency check in code, 1 AI picks 1 of 3 tools, reply in his language" width="100%">
</p>

The farmer doesn't open any app. He just talks. 1 AI listens and picks the right tool, and the answer comes back in the same language he asked in.

| he asks | where the answer comes from |
| --- | --- |
| "Lakshmi ఈ రోజు ఎన్ని liters ichindi?" | 🐄 his own records. the AI writes the SQL |
| "does Gir handle hot weather" | 📚 the farming knowledge base |
| "my cow has a fever, what do I do" | 📚 the knowledge base, general guidance only, never a medicine dose |
| "my cow fell down and can't breathe" | 🚨 skips the AI and tells him to call the vet now |
| "how much can I sell my 4 year old Gir for" | 💰 past sales of similar cows, worked out by fixed code |

---

## the AI writes the SQL, so I locked it in 4 walls

<p align="center">
  <img src="assets/readme/safety_layers.svg" alt="4 walls, check_sql, read only login, row level security, timeout and row cap" width="100%">
</p>

Letting an AI write SQL on farmer data sounds scary, and it should. So the AI never touches the database directly. I tested the walls on the real agent login.

| I tried | what happened |
| --- | --- |
| FM001 is calling, ask for FM003's cows and milk | 0 rows |
| no farmer set at all | 0 rows |
| delete cows with the agent login | permission denied |
| same count on my owner login | 208, because the owner skips the filter |

---

## how I tested the AI's SQL

<p align="center">
  <img src="assets/readme/sql_rounds.svg" alt="SQL score by round, 0%, 58%, 81%, 81%, 92%" width="100%">
</p>

I wrote 50 farmer questions in English, Telugu, Hindi and Hinglish, each with the correct SQL as an answer key. The script runs the AI's SQL and the answer key's SQL and compares the actual results. Questions like "show me another farmer's cows" have no number to check, so I mark those for review instead of scoring them.

Round 3 taught me something. Some of the "AI mistakes" were actually mistakes in my answer key.

**Then I ran the same test on 2 models.** Scores move a few points from run to run even at temperature 0, so I compared both on the same run.

| | gpt-oss-120b | gpt-oss-20b |
| --- | --- | --- |
| score on the 26 graded questions | **88%** (23 of 26) | 81% (21 of 26) |
| empty answers | **0 of 50** | 3 of 50 |
| cow name said in Telugu script | **found the cow** | searched in Telugu letters, found nothing |
| replied in the farmer's language | **every time** | 3 slips |

I picked 120b. A wrong answer is bad, but saying nothing on a call is worse.

---

## the knowledge base

<p align="center">
  <img src="assets/readme/knowledge_pipeline.svg" alt="19 documents, Docling, 2 reader check with 31 fixes, 628 chunks, bge-small embeddings, Neon" width="100%">
</p>

For general questions the agent needs real documents, so I used official ones from NDDB, DAHD and ICRISAT first. Where they had gaps, I wrote my own from researched references and labelled them clearly as mine.

The government brochures are images, not text. That's where it got interesting.

<p align="center">
  <img src="assets/readme/meme_ocr_table.svg" alt="the feed table on the page versus the same table after plain OCR" width="88%">
</p>

<p align="center">
  <img src="assets/readme/meme_two_readers.svg" alt="Docling read 13-14 percent, OCR read 3-14 percent, the PDF says 3-14" width="88%">
</p>

After the fixes I cut every document at its own headings, because the author already split it by topic. 628 chunks, most of them around 90 tokens. Each chunk becomes 384 numbers with bge-small on my laptop, and everything sits in Neon with pgvector for meaning and a keyword index for exact words like FMD, 1962 or Murrah.

Farmers ask in Telugu and Hindi but the documents are English. The AI writes the search query itself when it calls the tool, so it always searches in English. That keeps the search model small and fast.

---

## not starting from zero

I built a banking version of this first, [Banking Voice Agent](https://github.com/niharnandala/Banking_Voice_Agent_With_intelligent_Routing). On 95 labelled cases it got 95.8% intent accuracy and 93.7% language accuracy, with a 2.97 s median latency.

[demo video](https://drive.google.com/file/d/1S4kGOt0-BQXdQx4PE6W_UFVGNt6d65on/view) · [live app](https://banking-voice-agent-with-intelligent.onrender.com/ui)

The farm one is a new design, 1 AI with 3 tools instead of a router with separate handlers, and the AI writes SQL instead of picking from fixed queries.

---

## where it is now

- [x] farm database, 5 farmers and 208 animals with 3 months of records
- [x] the 4 walls around the AI's SQL, tested
- [x] 50 question SQL test, 92% after 5 rounds, gpt-oss-120b chosen
- [x] marketplace sales in its own database with its own read only login
- [x] knowledge base, 19 documents checked, 628 chunks embedded and loaded into Neon
- [ ] hybrid search (meaning + keyword) and a 30 question retrieval test
- [ ] the agent loop that ties the 3 tools together
- [ ] voice, speech to text and text to speech for Telugu and Hindi

---

## the honest parts

- I am building this on free tiers. The average AI time is 10.2 s with free tier slowdowns, and about 1.3 to 2 s when Groq is not throttling me.
- Each database query takes about 3 s right now because it opens a new connection every time. Keeping 1 connection open is on my list.
- The farm records and the 800 cattle sales are generated sample data, not real farms.
- The documents I wrote myself are researched but not checked by a vet yet. Each one says so at the top.
- The agent never diagnoses or gives a medicine dose. For that it tells the farmer to call a vet.
- Prices are estimates from similar past sales, never a promise.
- The search isn't measured yet. The numbers above are for the SQL side.
- The first version runs in the browser with a mic. Real phone calls come after that.

<details>
<summary><b>how the project is laid out</b></summary>

```
app/            the code that runs on a call (agent prompt, tools, database door)
pipelines/      offline jobs, PDFs to searchable chunks
db/             SQL to build the farm, marketplace and knowledge tables
data/knowledge/ sources list, my written documents, extracted text and chunks
evals/          the 50 question SQL test and its results
tests/          safety checks for the query layer
```

Every folder has its own README saying what's inside and why.

</details>
