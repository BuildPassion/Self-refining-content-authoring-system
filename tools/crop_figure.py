"""Crop a figure from a PDF page using bounding box coordinates.

Usage: python tools/crop_figure.py <input.pdf> <page_num> <x0> <y0> <x1> <y1> <output.png> [--dpi 300]

Coordinates are normalized (0.0 to 1.0) relative to page dimensions.
Uses pymupdf (fitz) for high-quality rendering.
"""
import sys
from pathlib import Path


def crop(pdf_path: str, page_num: int, x0: float, y0: float,
         x1: float, y1: float, output_path: str, dpi: int = 300):
    """Crop a region from a PDF page and save as PNG."""
    import fitz
    doc = fitz.open(pdf_path)
    page = doc[page_num - 1]
    rect = page.rect
    crop_rect = fitz.Rect(
        rect.x0 + x0 * rect.width,
        rect.y0 + y0 * rect.height,
        rect.x0 + x1 * rect.width,
        rect.y0 + y1 * rect.height,
    )
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat, clip=crop_rect)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    pix.save(output_path)
    print(f"Cropped figure to {output_path} ({pix.width}x{pix.height}px)")


if __name__ == "__main__":
    if len(sys.argv) < 8:
        print("Usage: python tools/crop_figure.py <input.pdf> <page_num> <x0> <y0> <x1> <y1> <output.png> [--dpi 300]")
        sys.exit(1)
    dpi = 300
    if "--dpi" in sys.argv:
        dpi = int(sys.argv[sys.argv.index("--dpi") + 1])
    crop(sys.argv[1], int(sys.argv[2]),
         float(sys.argv[3]), float(sys.argv[4]),
         float(sys.argv[5]), float(sys.argv[6]),
         sys.argv[7], dpi)
