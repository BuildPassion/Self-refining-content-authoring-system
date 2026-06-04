"""Extract images from a PDF using pymupdf."""
import sys, json, fitz
from pathlib import Path


def extract(pdf_path: str, output_dir: str, min_size_px: int = 100):
    doc = fitz.open(pdf_path)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    manifest = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        for img_idx, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            pix = fitz.Pixmap(doc, xref)
            if pix.n >= 5:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            if pix.width >= min_size_px and pix.height >= min_size_px:
                fname = f"page_{page_num+1}_fig_{img_idx+1}.png"
                pix.save(str(Path(output_dir) / fname))
                manifest.append({"file": fname, "page": page_num + 1,
                                 "width": pix.width, "height": pix.height})
    (Path(output_dir) / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Extracted {len(manifest)} images to {output_dir}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/extract_images.py <input.pdf> <output_dir> [min_size_px]")
        sys.exit(1)
    extract(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100)
