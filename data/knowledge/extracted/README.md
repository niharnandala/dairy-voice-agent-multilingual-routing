# extracted

Text pulled out of the PDFs in `raw/`. There are 4 folders because I tried more than one way.

- `pdf_text/` and `ocr_text/` are from my first script (`extract_text.py`). Plain text, page by page. Tables and boxes came out scrambled here, so I don't use these for chunking anymore. I keep them because they work as a second reader for checking numbers.
- `docling_raw/` is what Docling gave straight away, mistakes included. It also has the untouched copies (`*.before_fixes.md`). Docling writes here when you run it.
- `docling_after_clean/` is the final version. Every number was checked against the second reader and the real PDF, and all 31 fixes are listed in `FIXES.md` there. **Chunking reads from this folder only.**
