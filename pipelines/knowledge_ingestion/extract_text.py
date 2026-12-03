# turns every pdf in sources/ into a .txt file i can open and read.
# brochures are pictures of text, so they go through ocr (tesseract).
# text pdfs already have text inside, so i just pull it out.
# each page gets a marker like "=== page 3 ===" so i know where text came from.

import os
import fitz                      # pymupdf, reads pdfs and turns pages into images
import pytesseract
from PIL import Image

# where tesseract is installed on my laptop
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

BASE = "data/knowledge"
BROCHURES_IN  = BASE + "/raw/brochures"
TEXT_IN       = BASE + "/raw/pdfs"
BROCHURES_OUT = BASE + "/extracted/ocr_text"
TEXT_OUT      = BASE + "/extracted/pdf_text"


def ocr_pdf(pdf_path):
    # each page becomes a picture, then tesseract reads the letters off it
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc, start=1):
        pix = page.get_pixmap(dpi=300)       # 300 dpi, sharp enough for small print
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        text = pytesseract.image_to_string(img, lang="eng+hin")
        pages.append("=== page " + str(i) + " ===\n" + text.strip())
    return "\n\n".join(pages)

def read_text_pdf(pdf_path):
    # the text is already inside the pdf, so just take it out page by page
    doc = fitz.open(pdf_path)
    pages = []
    for i, page in enumerate(doc, start=1):
        pages.append("=== page " + str(i) + " ===\n" + page.get_text().strip())
    return "\n\n".join(pages)


def run_folder(in_folder, out_folder, extract):
    os.makedirs(out_folder, exist_ok=True)
    for name in sorted(os.listdir(in_folder)):
        if not name.lower().endswith(".pdf"):
            continue
        out_path = os.path.join(out_folder, name[:-4] + ".txt")   # same name, .txt
        if os.path.exists(out_path):
            print("already done, skipping:", name)               # ocr is slow, don't redo it
            continue
        print("working on:", name)
        text = extract(os.path.join(in_folder, name))
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
        print("   saved", len(text), "characters ->", out_path)


run_folder(BROCHURES_IN, BROCHURES_OUT, ocr_pdf)
run_folder(TEXT_IN, TEXT_OUT, read_text_pdf)