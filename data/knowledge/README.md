# knowledge

Everything the agent can read to answer general farming questions (not the farmer's own records, those are in the database).

- `sources.csv` lists every real document, who published it and the official link. Anyone can download them again from there.
- `raw/` has the original PDFs.
- `extracted/` has the text pulled out of them.
- `synthesized/` has the documents I wrote myself to fill gaps.
- `processed/` will have the chunks.

`raw/`, `extracted/` and `processed/` are kept off GitHub, because the PDFs belong to their publishers. Only these README files go up.
