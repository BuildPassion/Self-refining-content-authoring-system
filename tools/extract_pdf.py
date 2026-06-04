"""Extract text from a PDF file with page markers."""
import sys, pdfplumber
from pathlib import Path


def extract(pdf_path: str, output_path: str):
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            text_parts.append(f"--- PAGE {i} ---\n{text}")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text("\n\n".join(text_parts), encoding="utf-8")
    print(f"Extracted {len(text_parts)} pages to {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/extract_pdf.py <input.pdf> <output.txt>")
        sys.exit(1)
    extract(sys.argv[1], sys.argv[2])
