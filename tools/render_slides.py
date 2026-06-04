"""Render PowerPoint slides to PNG images for visual self-review.

Usage: python tools/render_slides.py <input.pptx> <output_dir> [--dpi 150]

Attempts methods in order:
1. PowerPoint COM automation (Windows, if PowerPoint installed)
2. LibreOffice headless (cross-platform)
3. pdf2image fallback (via LibreOffice -> PDF -> images)

Outputs one PNG per slide: slide_01.png, slide_02.png, etc.
Also outputs a manifest.json with slide count and file paths.
"""
import sys
import json
import subprocess
import shutil
from pathlib import Path


def render_via_libreoffice(pptx_path: str, output_dir: str, dpi: int = 150):
    """Use LibreOffice to convert PPTX to individual PNGs."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    pdf_dir = out / "_temp_pdf"
    pdf_dir.mkdir(exist_ok=True)
    lo_path = shutil.which("libreoffice") or shutil.which("soffice")
    if not lo_path:
        raise RuntimeError("LibreOffice not found. Install LibreOffice or use PowerPoint COM.")
    subprocess.run([
        lo_path, "--headless", "--convert-to", "pdf",
        "--outdir", str(pdf_dir), pptx_path
    ], check=True, capture_output=True)

    pdf_file = list(pdf_dir.glob("*.pdf"))[0]

    try:
        from pdf2image import convert_from_path
        images = convert_from_path(str(pdf_file), dpi=dpi)
        manifest = []
        for i, img in enumerate(images, 1):
            fname = f"slide_{i:02d}.png"
            img.save(str(out / fname))
            manifest.append({"slide": i, "file": fname,
                             "width": img.width, "height": img.height})
        return manifest
    finally:
        shutil.rmtree(pdf_dir, ignore_errors=True)


def render_via_comtypes(pptx_path: str, output_dir: str, dpi: int = 150):
    """Use PowerPoint COM automation on Windows."""
    import comtypes.client
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pptx_abs = str(Path(pptx_path).resolve())

    ppt_app = comtypes.client.CreateObject("PowerPoint.Application")
    ppt_app.Visible = 1
    pres = ppt_app.Presentations.Open(pptx_abs, WithWindow=False)

    manifest = []
    for i, slide in enumerate(pres.Slides, 1):
        fname = f"slide_{i:02d}.png"
        slide.Export(str(out / fname), "PNG", int(13.333 * dpi), int(7.5 * dpi))
        manifest.append({"slide": i, "file": fname})
    pres.Close()
    ppt_app.Quit()
    return manifest


def render_via_pptx2png(pptx_path: str, output_dir: str, dpi: int = 150):
    """Use pptx2png (pure Python) to render slides to PNGs."""
    from pptx2png import topng
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    scale = max(1, dpi // 96)
    topng(pptx_path, str(out), scale=scale)

    manifest = []
    for png in sorted(out.glob("Slide_*.png")):
        slide_num = int(png.stem.split("_")[1])
        std_name = f"slide_{slide_num:02d}.png"
        target = out / std_name
        if png.name != std_name:
            png.rename(target)
        from PIL import Image
        img = Image.open(str(target))
        manifest.append({"slide": slide_num, "file": std_name,
                         "width": img.width, "height": img.height})
    return manifest


def render(pptx_path: str, output_dir: str, dpi: int = 150):
    """Try all rendering methods in order of preference."""
    manifest = None

    # Try pptx2png first (pure Python, no system dependencies)
    try:
        manifest = render_via_pptx2png(pptx_path, output_dir, dpi)
    except Exception:
        pass

    # Try PowerPoint COM on Windows
    if manifest is None and sys.platform == "win32":
        try:
            manifest = render_via_comtypes(pptx_path, output_dir, dpi)
        except Exception:
            pass

    # Try LibreOffice
    if manifest is None:
        try:
            manifest = render_via_libreoffice(pptx_path, output_dir, dpi)
        except Exception as e:
            print(f"WARNING: No rendering method available ({e}). "
                  "Install pptx2png, PowerPoint, or LibreOffice for slide rendering.",
                  file=sys.stderr)
            manifest = []

    manifest_path = Path(output_dir) / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"Rendered {len(manifest)} slides to {output_dir}")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/render_slides.py <input.pptx> <output_dir> [--dpi 150]")
        sys.exit(1)
    dpi = 150
    if "--dpi" in sys.argv:
        dpi = int(sys.argv[sys.argv.index("--dpi") + 1])
    render(sys.argv[1], sys.argv[2], dpi)
