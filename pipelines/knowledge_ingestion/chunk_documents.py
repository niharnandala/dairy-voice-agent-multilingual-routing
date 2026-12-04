# turns my cleaned knowledge files into small chunks that search can find
# input: docling_after_clean (.md) and synthesized (.txt)
# output: one file, processed/chunks.jsonl, one chunk per line

import os
import re
import csv
import json
import html
import unicodedata

KNOWLEDGE = "data/knowledge"

# the only 2 places chunking reads from
INPUT_FOLDERS = [
    KNOWLEDGE + "/extracted/docling_after_clean",
    KNOWLEDGE + "/synthesized",
]
OUTPUT_FILE = KNOWLEDGE + "/processed/chunks.jsonl"

TINY_SECTION = 30   # a section smaller than this (in tokens) gets joined to the next one
MAX_CHUNK = 400     # a section bigger than this gets cut into pieces
PIECE_SIZE = 300    # size of each cut piece
OVERLAP = 50        # how much of the previous piece repeats at the start of the next one

# bullet shapes and symbols that docling copied but mean nothing as text
JUNK_SYMBOLS = "■◆★●□»口\u00ad"   # \u00ad is an invisible soft hyphen


def main():
    all_chunks = []

    for path in list_input_files():
        doc = read_document(path)                    # name, title and the text
        doc["text"] = clean_text(doc["text"])        # remove junk marks and image markers
        sections = split_into_sections(doc["text"])  # cut at every ## heading
        sections = join_tiny_sections(sections)      # glue near-empty sections to the next one

        doc_chunks = []
        for section in sections:
            doc_chunks.extend(make_chunks(doc, section))  # 1 chunk, or a few pieces if it's big

        add_ids(doc_chunks, doc["name"])
        all_chunks.extend(doc_chunks)

    save_jsonl(all_chunks, OUTPUT_FILE)
    print_summary(all_chunks)


def count_tokens(text):
    # rough count, 1 word is about 1.3 tokens, good enough to decide sizes
    return int(len(text.split()) * 1.3)


def list_input_files():
    # every file chunking should read, from both folders
    # FIXES.md is my fix log and README.md explains the folder, neither is farming knowledge
    skip = ["FIXES.md", "README.md"]
    paths = []

    for folder in INPUT_FOLDERS:
        for name in sorted(os.listdir(folder)):
            if name in skip:
                continue
            if name.endswith(".md") or name.endswith(".txt"):
                paths.append(os.path.join(folder, name))

    return paths


def read_document(path):
    # one file in, one dictionary out: its name, its title and the text
    name = os.path.basename(path).rsplit(".", 1)[0]     # "dahd_kcc_brochure"
    with open(path, encoding="utf-8") as f:
        content = f.read()

    if path.endswith(".md"):
        title = find_in_sources(name)
        text = content
    else:
        title, text = split_header(content)

    return {"name": name, "title": title, "text": text}


def find_in_sources(name):
    # sources.csv has the real title of every official document
    with open(KNOWLEDGE + "/sources.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["file"] == name + ".pdf":
                return row["title"]
    # if a file is missing from sources.csv i want to know, not silently get a blank title
    raise ValueError(name + " is not in sources.csv")


def split_header(content):
    # my written files start with lines like "title: ..." then one blank line, then the text
    header, text = content.split("\n\n", 1)
    for line in header.split("\n"):
        if line.startswith("title:"):
            return line[len("title:"):].strip(), text
    return "", text


def clean_text(text):
    # &amp; -> &, &gt; -> >
    text = html.unescape(text)

    # wide letters like ｒｉｎ (an ocr mistake) -> normal r i n
    text = unicodedata.normalize("NFKC", text)

    # image markers have no text, so they go
    text = text.replace("<!-- image -->", "")

    # empty checkboxes "- [ ] " -> normal bullet "- "
    text = text.replace("- [ ] ", "- ")

    # bullet shapes and chinese characters that were really bullet icons read wrong
    for symbol in JUNK_SYMBOLS:
        text = text.replace(symbol, "")
    text = re.sub(r"[\u4e00-\u9fff]", "", text)

    # tidy spaces: no double spaces, no spaces at line ends, at most 1 empty line in a row
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def split_into_sections(text):
    # every "## " line starts a new section, the lines below it belong to it
    sections = []
    heading = ""          # text before the first ## has no heading, but i still keep it
    lines = []

    for line in text.split("\n"):
        if line.startswith("## "):
            sections.append({"heading": heading, "text": "\n".join(lines).strip()})
            heading = line[3:].strip()      # "## Feeding of Silage" -> "Feeding of Silage"
            lines = []
        else:
            lines.append(line)

    # the last section has no next heading to close it, so i add it here
    sections.append({"heading": heading, "text": "\n".join(lines).strip()})

    # drop the empty one you get when a file starts straight with a heading
    return [s for s in sections if s["heading"] or s["text"]]


def join_tiny_sections(sections):
    # a tiny section (like a title with nothing under it) is not useful alone,
    # so i carry it forward and stick it to the front of the next section
    result = []
    carry = None

    for s in sections:
        if carry:
            s = {"heading": join_headings(carry["heading"], s["heading"]),
                 "text": (carry["text"] + "\n" + s["text"]).strip()}
            carry = None

        # a heading with no text is always carried, even a long heading
        if not s["text"] or count_tokens(s["heading"] + " " + s["text"]) < TINY_SECTION:
            carry = s          # too small, keep it in hand for the next one
        else:
            result.append(s)

    # a tiny section at the very end has no next one, so it goes onto the last kept section
    if carry:
        if result:
            last = result[-1]
            last["text"] = (last["text"] + "\n" + carry["heading"] + "\n" + carry["text"]).strip()
        else:
            result.append(carry)   # the whole file was tiny, keep it anyway

    return result


def join_headings(first, second):
    # "LUMPY SKIN DISEASE" + "Cause" -> "LUMPY SKIN DISEASE > Cause"
    if first and second:
        return first + " > " + second
    return first or second


def make_chunks(doc, section):
    # a normal section is one chunk as it is
    # a big one gets cut at line breaks, so a bullet or a table row is never cut in half
    if count_tokens(section["text"]) <= MAX_CHUNK:
        pieces = [section["text"]]
    else:
        pieces = cut_into_pieces(section["text"])

    # every piece keeps its document and heading, so even a cut piece knows where it came from
    return [{"doc": doc["name"], "title": doc["title"],
             "heading": section["heading"], "text": piece}
            for piece in pieces]


def cut_into_pieces(text):
    # fill a piece line by line until it's about PIECE_SIZE,
    # then start the next piece with the last few lines again (the overlap)
    # so an idea that sits across the cut is not lost
    pieces = []
    current = []

    for line in text.split("\n"):
        if current and count_tokens("\n".join(current + [line])) > PIECE_SIZE:
            pieces.append("\n".join(current))
            current = last_lines_for_overlap(current) + [line]
        else:
            current.append(line)

    if current:
        pieces.append("\n".join(current))
    return pieces


def last_lines_for_overlap(lines):
    # take lines from the end until i have about OVERLAP tokens
    kept = []
    for line in reversed(lines):
        if count_tokens("\n".join([line] + kept)) > OVERLAP:
            break
        kept.insert(0, line)
    return kept


def add_ids(chunks, name):
    # dahd_kcc_brochure__001, __002 ... same input always gives the same ids
    for number, chunk in enumerate(chunks, start=1):
        chunk["id"] = name + "__" + str(number).zfill(3)


def save_jsonl(chunks, path):
    # one chunk per line, so the next step can read it line by line
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")


def print_summary(chunks):
    # a quick look so i can see by eye if something went wrong
    sizes = [count_tokens(c["text"]) for c in chunks]
    print("chunks:", len(chunks))
    print("smallest:", min(sizes), "biggest:", max(sizes), "average:", sum(sizes) // len(sizes))

    per_doc = {}
    for c in chunks:
        per_doc[c["doc"]] = per_doc.get(c["doc"], 0) + 1
    for name, count in per_doc.items():
        print("  ", name, count)

    print("saved to", OUTPUT_FILE)


if __name__ == "__main__":
    main()