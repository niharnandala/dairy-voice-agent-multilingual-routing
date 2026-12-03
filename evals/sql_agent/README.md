# sql agent test

This checks if the AI writes the right SQL for real farmer questions.

`questions.csv` has 50 questions in English, Telugu, Hindi and Hinglish, each with the correct SQL (the answer key). `run_eval.py` asks the AI each question, runs its SQL and compares the result with the answer key's result. Some edge questions (like asking about another farmer) are marked REVIEW, because there the right behaviour is to refuse, not to give a number.

Run it from the project root.

```
python -m evals.sql_agent.run_eval openai/gpt-oss-120b GROQ_API_KEY_1
```

Every run saves a file in `results/` named by date and model. That's how I picked 120b over 20b. One thing I know is still wrong, Q19 in the answer key counts sold cows too, it should count only active cows.
