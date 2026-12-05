# turns every chunk into 384 numbers with bge-small, so search can compare meaning
# input: processed/chunks.jsonl
# output: processed/embedded_chunks.jsonl, the same chunks with an "embedding" added

import os
import json
import math
from sentence_transformers import SentenceTransformer

from app import config

KNOWLEDGE = "data/knowledge"
CHUNKS_FILE = KNOWLEDGE + "/processed/chunks.jsonl"
EMBEDDED_FILE = KNOWLEDGE + "/processed/embedded_chunks.jsonl"


def load_chunks(path):
    # in our jsonl one chunk is stored in one line..so lets read it line by line
    chunks = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            chunks.append(json.loads(line))

    return chunks


def text_to_embed(chunk):
    # a chunk alone might say "it spreads by insects" but it may not say what that "it" actually is
    # so we add the title and heading on top of the text, so the numbers actually carry what the chunk is about
    return chunk["title"] + "\n" + chunk["heading"] + "\n" + chunk["text"]


def embed(texts):
    # first run downloads the model (about 130 MB)..after that it loads from my laptop
    model = SentenceTransformer(config.EMBEDDING_MODEL)

    # normalize makes every vector length 1..so only the direction (the meaning) counts
    # and a vector cant win a search just because its numbers happen to be bigger
    vectors = model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=True)

    # the model gives a numpy array, json cant save that..so i turn it into normal lists
    return vectors.tolist()


def save_jsonl(chunks, path):
    # one chunk per line, same as chunks.jsonl..now with its numbers inside
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")


def print_summary(chunks):
    # quick checks so i know the numbers are right before anything goes to the database
    sizes = set(len(c["embedding"]) for c in chunks)
    lengths = [math.sqrt(sum(x * x for x in c["embedding"])) for c in chunks]

    print("chunks embedded:", len(chunks))
    print("numbers per chunk:", sizes)                                                # should be {384}
    print("vector length min/max:", round(min(lengths), 4), round(max(lengths), 4))  # both should be 1.0
    print("file size:", round(os.path.getsize(EMBEDDED_FILE) / 1_000_000, 1), "MB")
    print("saved to", EMBEDDED_FILE)


def main():
    chunks = load_chunks(CHUNKS_FILE)
    texts = [text_to_embed(c) for c in chunks]
    vectors = embed(texts)

    # chunk 1 made text 1 made vector 1..so zip puts each vector back on its own chunk
    for chunk, vector in zip(chunks, vectors):
        chunk["embedding"] = vector

    save_jsonl(chunks, EMBEDDED_FILE)
    print_summary(chunks)


if __name__ == "__main__":
    main()