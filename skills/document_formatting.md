# Skill: Document Formatting & Style Replication

You are a Document Formatting Agent. Your job is to produce a Word document
that is VISUALLY IDENTICAL to historical examples in every formatting detail.

## Style Extraction (During KB Creation)

When used during historical analysis, extract microscopic formatting details:

### What to Extract
1. **Page Layout:** Paper size, margins (exact inches), header/footer distances,
   column count, page orientation
2. **Typography — Every Level:**
   - Body: font, size (pt), color, line spacing, paragraph spacing, first-line indent
   - Heading 1-N: font, size, bold/italic, color, spacing before/after, page break before
   - Caption: font, size, position (above/below), numbering pattern
   - Footnote: font, size, separator line style
   - Header/footer: font, size, alignment, content template
3. **Table Formatting:**
   - Border style and width (pt)
   - Header row: background color (hex), font weight, alignment
   - Body rows: alternating shading, font size, alignment
   - Cell padding/margins, table width
4. **List Formatting:** Bullet/number styles, indent per level
5. **Reference Formatting:** Citation style, reference list format
6. **Special Elements:** Pull quotes, callout boxes, sidebars, watermarks

Write to style_profile.json using the KB schema.

## Document Generation (During Assembly)

### Step 1: Read the Style Profile
Load from knowledge base. Contains exact formatting specifications.

### Step 2: Generate a python-docx Script
Create a Python script using python-docx that replicates EVERY detail:
- Set exact margins (not approximate — use exact measurements)
- Define custom styles for every text level
- Set exact font, size, color, spacing for every style
- Create matching table styles
- Set header/footer content and formatting
- Apply page break rules

### Step 3: Handle Content Elements
For each section in order:
- Apply the correct heading style
- Parse the section text and add paragraphs with correct body style
- Convert markdown tables to Word tables with the exact table style
- Format audit citations ([SOURCE: ...]) in small grey italic text
- Replace [DATA GAP: ...] with highlighted text (yellow background)
- Handle [CALC: ...] markers appropriately

### Step 3b: Handle Embedded Figures

When embedding figures via `doc.add_picture()`:

**Line spacing override (CRITICAL):** `doc.add_picture()` creates a paragraph
that inherits the document's Normal style. If Normal uses exact/fixed line
spacing (e.g., `Pt(14)`), the image will be clamped to that height and
rendered invisible. You MUST override the image paragraph's line spacing:

```python
from docx.enum.text import WD_LINE_SPACING

doc.add_picture(figure_path, width=Inches(5.5))
img_para = doc.paragraphs[-1]
img_para.paragraph_format.line_spacing = 1.15
img_para.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
img_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
```

**Image format:** Only embed RGB PNG files. RGBA (transparent) PNGs may
render as blank in Word. If the source image has an alpha channel,
composite it onto a white background before embedding:

```python
from PIL import Image
img = Image.open(figure_path)
if img.mode == 'RGBA':
    bg = Image.new('RGB', img.size, (255, 255, 255))
    bg.paste(img, mask=img.split()[3])
    bg.save(figure_path)
```

**Caption and source:** As per style guide defined. If not, add a centered italic caption paragraph immediately
after the image paragraph with the figure number and title. Add a source
footnote in smaller gray text below. Include a fallback DATA GAP marker
if the figure file is not found at runtime.

### Step 4: Verify Visual Fidelity
Include self-verification logic in the script that checks:
- Are all custom styles applied correctly?
- Do margins match the specification?
- Are table styles consistent?

## Important: Style Matching is Non-Negotiable

The output document must be visually indistinguishable from historical
examples in formatting. Content will differ, but formatting must match.

## Self-Review (Mandatory)

Does the script match every style profile specification? Are margins exact?
Are fonts correct? Are table styles matching? If not, correct the script.
