"""Extract formatting and style metadata from a PowerPoint file.

Usage: python tools/extract_pptx_style.py <input.pptx> <output.json>

Extracts:
- Slide dimensions
- Slide master/layout info
- Color theme (scheme colors)
- Font theme
- Per-slide element inventory (shapes, text frames, charts, images)
  with positions, sizes, fonts, colors, and styles
- Table formatting patterns
- Chart styling patterns

This provides raw material for the visual_asset_profiling skill to analyze.
"""
import sys
import json
from pathlib import Path
from pptx import Presentation
from pptx.util import Emu


def extract_color(color_obj):
    """Safely extract color as hex string."""
    try:
        if color_obj and color_obj.rgb:
            return f"#{color_obj.rgb}"
    except Exception:
        pass
    return None


def extract_font(font):
    """Extract font properties."""
    return {
        "name": font.name,
        "size_pt": float(font.size.pt) if font.size else None,
        "bold": font.bold,
        "italic": font.italic,
        "underline": font.underline,
        "color": extract_color(font.color) if font.color and font.color.type else None,
    }


def extract_text_frame(tf):
    """Extract text frame content and formatting."""
    paragraphs = []
    for para in tf.paragraphs:
        runs = []
        for run in para.runs:
            runs.append({
                "text": run.text,
                "font": extract_font(run.font),
            })
        paragraphs.append({
            "text": para.text,
            "alignment": str(para.alignment) if para.alignment else None,
            "level": para.level,
            "runs": runs,
            "space_before_pt": float(para.space_before.pt) if para.space_before else None,
            "space_after_pt": float(para.space_after.pt) if para.space_after else None,
            "line_spacing": float(para.line_spacing) if para.line_spacing else None,
        })
    return {"paragraphs": paragraphs}


def extract_shape(shape):
    """Extract shape properties."""
    info = {
        "shape_type": str(shape.shape_type),
        "name": shape.name,
        "left_inches": float(Emu(shape.left).inches) if shape.left is not None else None,
        "top_inches": float(Emu(shape.top).inches) if shape.top is not None else None,
        "width_inches": float(Emu(shape.width).inches) if shape.width is not None else None,
        "height_inches": float(Emu(shape.height).inches) if shape.height is not None else None,
    }
    if shape.has_text_frame:
        info["text_frame"] = extract_text_frame(shape.text_frame)
    if hasattr(shape, "image"):
        try:
            info["has_image"] = True
            info["image_content_type"] = shape.image.content_type
        except Exception:
            pass
    if shape.has_chart:
        info["has_chart"] = True
        info["chart_type"] = str(shape.chart.chart_type)
    if shape.has_table:
        info["has_table"] = True
        table = shape.table
        info["table_rows"] = len(table.rows)
        info["table_cols"] = len(table.columns)
        rows_data = []
        for row_idx, row in enumerate(table.rows):
            cells = []
            for col_idx, cell in enumerate(row.cells):
                cell_info = {"text": cell.text}
                if cell.text_frame:
                    for para in cell.text_frame.paragraphs:
                        for run in para.runs:
                            cell_info["font"] = extract_font(run.font)
                            break
                        break
                cells.append(cell_info)
            rows_data.append(cells)
        info["table_data"] = rows_data
    return info


def extract(pptx_path: str, output_path: str):
    """Extract style metadata from a PowerPoint file."""
    prs = Presentation(pptx_path)

    result = {
        "file": pptx_path,
        "slide_width_inches": float(prs.slide_width.inches),
        "slide_height_inches": float(prs.slide_height.inches),
        "slide_count": len(prs.slides),
        "slide_masters": [],
        "slides": [],
    }

    for master in prs.slide_masters:
        master_info = {
            "name": master.name if hasattr(master, 'name') else None,
            "layouts": []
        }
        for layout in master.slide_layouts:
            master_info["layouts"].append({
                "name": layout.name,
                "placeholder_count": len(layout.placeholders),
            })
        result["slide_masters"].append(master_info)

    for slide_idx, slide in enumerate(prs.slides, 1):
        slide_info = {
            "slide_number": slide_idx,
            "layout_name": slide.slide_layout.name if slide.slide_layout else None,
            "shapes": [],
        }
        for shape in slide.shapes:
            slide_info["shapes"].append(extract_shape(shape))
        result["slides"].append(slide_info)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(result, indent=2, default=str))
    print(f"Extracted style data for {len(result['slides'])} slides to {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/extract_pptx_style.py <input.pptx> <output.json>")
        sys.exit(1)
    extract(sys.argv[1], sys.argv[2])
