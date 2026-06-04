"""Extract text from a Word document with heading markers."""
import sys
from pathlib import Path
from docx import Document


def extract(docx_path: str, output_path: str):
    doc = Document(docx_path)
    parts = []
    for para in doc.paragraphs:
        style = para.style.name if para.style else "Normal"
        if "Heading" in style:
            level = int(style[-1]) if style[-1].isdigit() else 2
            parts.append(f"\n{'#' * level} {para.text}\n")
        else:
            parts.append(para.text)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text("\n".join(parts), encoding="utf-8")
    print(f"Extracted to {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/extract_docx.py <input.docx> <output.txt>")
        sys.exit(1)
    extract(sys.argv[1], sys.argv[2])
