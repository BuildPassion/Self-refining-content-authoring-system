"""Convert generated figures to EMF for PowerPoint embedding.

Usage:
  python tools/figure_to_emf.py matplotlib <script.py> <output.emf>
  python tools/figure_to_emf.py svg <input.svg> <output.emf>
  python tools/figure_to_emf.py plotly <script.py> <output.emf>

For matplotlib: the script must save to a file; this tool converts to EMF.
For SVG: converts SVG file directly to EMF.
For plotly: the script saves as SVG; this tool then converts to EMF.

EMF files embedded in PowerPoint can be ungrouped into native shapes.
"""
import sys
import subprocess
import shutil
from pathlib import Path


def svg_to_emf(svg_path: str, emf_path: str):
    """Convert SVG to EMF using Inkscape or LibreOffice."""
    inkscape = shutil.which("inkscape")
    if inkscape:
        subprocess.run([
            inkscape, svg_path, "--export-type=emf", f"--export-filename={emf_path}"
        ], check=True, capture_output=True)
        print(f"Converted to EMF via Inkscape: {emf_path}")
        return

    lo = shutil.which("libreoffice") or shutil.which("soffice")
    if lo:
        out_dir = str(Path(emf_path).parent)
        subprocess.run([
            lo, "--headless", "--convert-to", "emf", "--outdir", out_dir, svg_path
        ], check=True, capture_output=True)
        expected = Path(out_dir) / (Path(svg_path).stem + ".emf")
        if expected != Path(emf_path):
            expected.rename(emf_path)
        print(f"Converted to EMF via LibreOffice: {emf_path}")
        return

    raise RuntimeError("No SVG-to-EMF converter found. Install Inkscape or LibreOffice.")


def svg_to_png_fallback(svg_path: str, png_path: str):
    """Fallback: convert SVG to PNG when EMF converters are unavailable."""
    try:
        import cairosvg
        cairosvg.svg2png(url=svg_path, write_to=png_path, dpi=300)
        print(f"Converted to PNG (EMF fallback) via CairoSVG: {png_path}")
        return
    except ImportError:
        pass

    try:
        from PIL import Image
        import io
        svg_data = Path(svg_path).read_bytes()
        img = Image.open(io.BytesIO(svg_data))
        img.save(png_path)
        print(f"Converted to PNG (EMF fallback) via Pillow: {png_path}")
        return
    except Exception:
        pass

    raise RuntimeError("No SVG converter available. Install Inkscape, LibreOffice, or CairoSVG.")


def matplotlib_to_emf(script_path: str, output_path: str):
    """Run matplotlib script, convert output to EMF."""
    svg_temp = output_path.replace(".emf", "_temp.svg")

    result = subprocess.run(
        [sys.executable, script_path, svg_temp],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"ERROR running matplotlib script: {result.stderr}", file=sys.stderr)
        sys.exit(1)

    try:
        svg_to_emf(svg_temp, output_path)
    except RuntimeError:
        png_fallback = output_path.replace(".emf", ".png")
        svg_to_png_fallback(svg_temp, png_fallback)
        print(f"EMF conversion unavailable, produced PNG fallback: {png_fallback}")
    finally:
        Path(svg_temp).unlink(missing_ok=True)


def plotly_to_emf(script_path: str, output_path: str):
    """Run plotly script (saves as SVG), convert to EMF."""
    svg_temp = output_path.replace(".emf", "_temp.svg")
    result = subprocess.run(
        [sys.executable, script_path, svg_temp],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"ERROR running plotly script: {result.stderr}", file=sys.stderr)
        sys.exit(1)

    try:
        svg_to_emf(svg_temp, output_path)
    except RuntimeError:
        png_fallback = output_path.replace(".emf", ".png")
        svg_to_png_fallback(svg_temp, png_fallback)
        print(f"EMF conversion unavailable, produced PNG fallback: {png_fallback}")
    finally:
        Path(svg_temp).unlink(missing_ok=True)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python tools/figure_to_emf.py <matplotlib|svg|plotly> <source> <output.emf>")
        sys.exit(1)
    mode, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
    if mode == "matplotlib":
        matplotlib_to_emf(src, dst)
    elif mode == "svg":
        try:
            svg_to_emf(src, dst)
        except RuntimeError:
            png_fallback = dst.replace(".emf", ".png")
            svg_to_png_fallback(src, png_fallback)
    elif mode == "plotly":
        plotly_to_emf(src, dst)
    else:
        print(f"Unknown mode: {mode}. Use: matplotlib, svg, plotly", file=sys.stderr)
        sys.exit(1)
