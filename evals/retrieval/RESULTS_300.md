# retrieval test, 300 questions, 7 Dec 2026

## what I tested

300 questions in English, the way the AI will write its search query.

- 242 paraphrase questions. Each one written from a real chunk, asked the way a farmer would, without copying the chunk's words.
- 30 exact term questions, short searches with codes and names like FMD, HS, KCC, 1962, Lumpi-ProVacInd, Rule 47.
- 28 out of scope questions that the knowledge base can't answer (tractor, weather, PM Kisan, goat kid vaccine).

Every question has a split, A or B. I picked the weight for the score method on half A and checked it on half B, so the winner isn't just tuned to the questions it's scored on.

Methods compared, all looking at the top 10:

- meaning, bge-small only
- keyword, Postgres full text only
- rrf, merge by position (1 / (60 + position))
- score_X, rescale both to 0 to 1, then X times meaning + (1 minus X) times keyword

## results on half B (held out)

| method | hit@1 | hit@3 | hit@10 | MRR |
| --- | --- | --- | --- | --- |
| meaning | 88% | 99% | 100% | 0.930 |
| keyword | 75% | 88% | 97% | 0.827 |
| rrf | 82% | 96% | 99% | 0.898 |
| score 0.8 (picked on half A) | 89% | 99% | 100% | **0.938** |

On all 272 in scope questions, head to head on each question

- score 0.8 vs meaning, better on 12, worse on 5, same on 255
- rrf vs meaning, better on 17, worse on 31

## what it means

- rrf loses to meaning search alone. Keyword search drags documents that share words above the right one, like emergency_signs for "why do cows get sick right after calving".
- score 0.8 (80% meaning, 20% keyword) is the best, but only a little better than meaning alone. Most of its gain is on exact terms (hit@1 97% vs 93%).
- top 3 is enough. The right document is in the top 3 for 99% of questions.

## the "I don't know" check

Best meaning similarity of the top chunk

| | lowest | median | highest |
| --- | --- | --- | --- |
| in scope | 0.617 | about 0.80 | 0.908 |
| out of scope | 0.534 | 0.629 | 0.706 |

They overlap, so there is no clean cut. At 0.65, 2 of 272 real questions get wrongly refused and 17 of 28 out of scope ones get caught. The near misses are things close to farming, like "vaccine for goat kids" (0.706) and "crop insurance for paddy" (0.670). So the number can only be a first filter. The AI itself still has to check if the chunks actually answer the question.

## honest limits

- I wrote these questions from the chunks myself, so they are cleaner than a real farmer's question after speech to text.
- Each paraphrase question counts only the document it was written from. If another document answers it just as well, it counts as a miss. So the real numbers are a bit better than shown.
- This ran on a local copy of the search (same model, same keyword SQL, same merge). It matched the real Neon run on 172 of 180 results, and the 8 differences were ties in keyword score.
