# knowledge ingestion

This turns the farming PDFs into chunks the agent can search.

1. `extract_text.py` was my first way of getting text out. It reads text PDFs directly and runs Tesseract OCR on the image only brochures. Its output is in `data/knowledge/extracted/pdf_text` and `ocr_text`.
2. I later switched to Docling, because plain OCR broke tables, mixed up boxes and couldn't tell headings from sentences. Docling reads the page layout first. I ran it from the terminal, then checked every number against the OCR text and the real PDF and fixed the mistakes by hand. The final files are in `data/knowledge/extracted/docling_after_clean`.
3. `chunk_documents.py` (in progress) cuts those files into small pieces by heading, with a little overlap, so search can find the exact part that answers a question.

Next will come adding a short context line to each chunk, then embedding and loading into Neon.
