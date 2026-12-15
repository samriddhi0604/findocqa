"""Pre-compute the sample filing's chunks for the static (GitHub Pages) demo.

Uses the app's own loader and splitter, so the hosted demo shows the same chunks
the real service would create. Run from the project root after make_sample_pdf.py.
"""
import json

from app.rag.ingest import load_and_split_pdf

chunks = load_and_split_pdf("app/web/sample/meridian-freight-fy2026-sample.pdf")
out = [
    {"chunk_index": c.metadata["chunk_index"], "page": c.metadata.get("page"), "text": c.page_content}
    for c in chunks
]
with open("app/web/sample/chunks.json", "w") as f:
    json.dump(out, f, indent=1)
print(f"{len(out)} chunks")
