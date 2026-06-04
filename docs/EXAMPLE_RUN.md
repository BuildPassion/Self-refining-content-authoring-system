# Example Run — End-to-End Walkthrough (Anonymized)

> **Disclaimer.** This walkthrough is a faithful, step-by-step record of a real
> end-to-end run, but **every identifying detail has been replaced with a
> synthetic placeholder.** All study codes, product names, analyte names, brand
> color tokens, numeric data values, file names, and organization names below
> are **fictional and illustrative**. No real client, study, brand, or patient
> data appears in this document. Performance figures (cost, duration, turn
> counts, quality scores) are genuine system metrics and contain no confidential
> information.

This example shows what the platform actually does on a non-trivial,
two-part task that exercises the full pipeline:

- **Task 1** — insert a treatment-emergent adverse event (TEAE) figure into an
  existing clinical document (a Word file).
- **Task 2** — add a pharmacokinetic (PK) concentration-time slide to an
  existing branded slide deck.

Both tasks were run as a single project. Total wall-clock time was **~24
minutes** across two orchestrator runs at a total model cost of **~$5.27**.

---

## Key takeaways (read this first)

### 1. It reads the methodology before it acts
Before generating a single figure or line of document code, the orchestrator
read **6 skill files** (e.g., `visual_figure_matplotlib.md`,
`visual_figure_svg.md`, `visual_figure_comparison.md`,
`visual_source_parsing.md`). It does not improvise — it follows a defined
workflow, which makes runs reproducible and auditable.

### 2. It generates figures two ways, then picks the best
For the TEAE bar chart it produced the **same figure twice** — once with a
scientific plotting library and once as hand-authored vector markup — then
scored both on five weighted criteria and selected the winner.

| Criterion | Plotting library | Hand-authored vector |
|-----------|:---------------:|:--------------------:|
| Data fidelity | 9 | 9 |
| Brand compliance | 8 | 8 |
| Visual quality | **9** | 7 |
| Legibility | **9** | 7 |
| Editability | 8 | 7 |
| **Weighted total** | **8.7** | **7.7** |

### 3. It extracts data from dense source documents — with provenance
For the PK curves, the system searched a large (~380-page) source report,
located the relevant data table, and extracted the full set of timepoints for
two analytes (mean ± SD for both a test and a reference treatment). Every value
was traceable back to its source table, and the extraction was re-verified by a
validation script.

### 4. It maintains brand consistency
Visual outputs used design tokens read from a brand **style profile** (primary
and accent colors, typography, accent bars, footer format) rather than guessed
styling.

### 5. It recovered from a mid-run failure
A working-directory change broke the audit-logging hook during Run 1. The system
diagnosed the cause, reported exactly what had already completed, and Run 2
resumed from disk with no lost or duplicated work.

### 6. It verified its own output before finishing
After building the deck it rendered all slides to images and visually inspected
them — confirming the new slide was correct **and** that existing slides were
untouched.

---

## Pipeline flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ORCHESTRATOR (Opus)                            │
│  Reads orchestration.md → plans pathway → delegates work              │
└──────────────────────────────┬────────────────────────────────────────┘
                               │
            ┌──────────────────┼──────────────────┐
            ▼                  ▼                  ▼
   ┌─────────────┐    ┌──────────────┐    ┌──────────────┐
   │  Explore &   │    │  Read skills  │    │  Set up       │
   │  discover    │    │  & plan       │    │  workspace    │
   └──────┬───────┘    └──────┬───────┘    └──────┬───────┘
          └───────────────────┼───────────────────┘
                              ▼
            ┌─────────────────┴─────────────────┐
            ▼                                   ▼
   ┌─────────────────┐                 ┌─────────────────┐
   │  TASK 1: DOC      │                 │  TASK 2: SLIDES  │
   │  figure + embed   │                 │  PK curves +     │
   │  (2 tracks →      │                 │  deck extension  │
   │   compare → win)  │                 │  (extract → plot │
   │                   │                 │   → slide → QC)  │
   └────────┬──────────┘                 └────────┬─────────┘
            └──────────────────┬──────────────────┘
                              ▼
                  ┌───────────────────────┐
                  │  QUALITY REVIEW         │
                  │  render, inspect,       │
                  │  verify provenance,     │
                  │  confirm no regression  │
                  └───────────────────────┘
```

---

## Phase-by-phase

### Phase 1 — Startup & planning
`main.py` loaded the orchestration skill (~600 lines of methodology) as the
system prompt for a Claude Opus model. Rather than diving in, the orchestrator
launched parallel **exploration** actions: survey the document workspace, survey
the deck workspace, list available tools/skills, and confirm the source files
exist. (The system checks what is present instead of assuming.)

### Phase 2 — Methodology enforcement
It then read the skills that govern each capability it was about to use — the
equivalent of reading the SOPs before starting. Every figure and document
change that followed traces to a documented method.

### Phase 3 — Workspace setup & toolchain check
It created the output directories, verified the required Python libraries were
importable, and read the relevant **knowledge-base profiles** (a document style
profile and a brand/visual profile) before producing anything.

### Phase 4 — Task 1: multi-track figure generation

**Track 1 (plotting library).** A generated script produced a horizontal grouped
bar chart of TEAEs by category and relationship to treatment, styled for a
formal clinical report, exported as both a high-resolution PNG (for embedding)
and SVG (for editability).

*Illustrative* data definition from the generated script (synthetic values):

```python
# Illustrative categories and synthetic percentages
soc_labels = [
    "System Organ Class A",
    "System Organ Class B",
    "System Organ Class C",
    "System Organ Class D",
    "System Organ Class E",
]
related_pct     = [1.0, 0.0, 0.0, 2.0, 2.0]   # synthetic
not_related_pct = [0.0, 1.0, 1.0, 0.0, 2.0]   # synthetic

RELATED_COLOR     = "#4472C4"   # generic steel blue (illustrative)
NOT_RELATED_COLOR = "#A5A5A5"   # generic gray (illustrative)
FONT_FAMILY       = "Times New Roman"
```

**Track 2 (hand-authored vector).** Simultaneously, a hand-written SVG produced
the same chart from raw markup — a completely independent approach used as a
quality cross-check and fallback.

**Comparison & selection.** Using the comparison skill, the system scored both
tracks (table above). The plotting-library track won (8.7 vs 7.7) on visual
quality and legibility, with identical data fidelity; the vector track remained
a ready fallback.

### Phase 5 — Task 1: document embedding
The winning figure was embedded into the existing document-generation script
(centered, fixed width) with a formal caption and a source footnote, plus a
fallback "data gap" marker if the image were missing. After regeneration, the
file grew from ~40 KB (text-only) to ~115 KB — confirming the image embedded
successfully.

### Phase 6 — Task 2: data extraction with provenance
The PK source was a large clinical report (thousands of lines of extracted
text). The orchestrator:

1. Pattern-searched for the relevant table reference and concentration-time
   keywords to locate the data.
2. Read the table in chunks to capture every timepoint.
3. Spawned a dedicated **extraction sub-agent** for the table.
4. **Verified** the extracted data with a validation script.

*Illustrative* verification output (synthetic values):

```
Source: <relevant source table>, Study EXAMPLE-001
ANALYTE A:
  Unit: ng/mL
  Timepoints: 29 values
  Test peak: ~32,000 ng/mL near 1.0 h   (synthetic)
  Reference peak: ~33,000 ng/mL near 0.75 h (synthetic)
ANALYTE B:
  Unit: ng/mL
  Timepoints: 32 values
  Test peak: ~68 ng/mL near 3.0 h        (synthetic)
  Reference peak: ~69 ng/mL near 3.25 h   (synthetic)
```

Every number in the final figure traced back to the source table — the level of
provenance regulatory work requires.

### Phase 7 — Task 2: figure generation
A generated script produced a dual-panel **semi-logarithmic** concentration-time
plot (one panel per analyte) with ± SD error bars, distinct markers for test vs.
reference (colorblind-friendly), and brand color tokens applied from the style
profile. The code correctly handled log-scale edge cases:

```python
# Pre-dose concentrations are 0, which is undefined on a log axis.
test_m_log = np.where(test_m > 0, test_m, 0.1)   # floor for log scale
test_lo    = np.clip(test_m - test_s, 0.1, None) # clip error bars >= 0
plot_mask  = t_plot > 0                          # skip pre-dose points
```

The figure scored **8.6/10** on the quality rubric (full data fidelity, brand
compliance, clean dual-panel layout).

### Phase 8 — Task 2: slide creation & deck assembly
Instead of rebuilding the deck, the generated script **imported** the original
deck's design tokens and slide functions and appended one new slide — so any
future change to the base deck is inherited automatically:

```python
# Reuse the base deck's tokens and builders rather than copy-pasting them
from generate_deck import (
    SLIDE_W, SLIDE_H, PRIMARY_BLUE, PRIMARY_PINK, FONT,
    add_blank_slide, add_slide_title, add_footer,
    add_slide_1, add_slide_2, ...,   # existing slides preserved
)
```

The new slide carried a title, a context subtitle, the centered PK figure, a
"key finding" callout, a source reference, and the standard branded footer.

### Phase 9 — Quality verification
- **Document:** confirmed the size increase proving the figure embedded.
- **Deck:** rendered every slide to PNG and visually inspected the new slide and
  a sample of the originals, confirming all existing slides were intact.

### Handling failure
During Run 1, a `cd` changed the working directory and broke the audit hook
(which expected its config at a fixed location). The system diagnosed it
("avoid changing directories; use absolute paths"), reported precisely what had
already been completed, and Run 2 resumed from the on-disk artifacts and
finished the remaining work. **No work was lost.**

---

## Run economics

| Metric | Run 1 | Run 2 | Total |
|--------|:-----:|:-----:|:-----:|
| Orchestrator model | Opus | Opus | — |
| Duration | ~810 s | ~650 s | ~24 min |
| Turns (tool calls + thinking) | 37 | 51 | 88 |
| Files read | ~40 | ~50 | ~90 |
| Files written | 4 | 10 | 14 |
| Cost | ~$2.71 | ~$2.56 | **~$5.27** |

---

## What this demonstrates

1. **Methodology-first** — skills are read before work begins, so output is
   consistent and auditable.
2. **Best-of-N generation** — multiple options scored against defined criteria;
   the best is selected and the rest are fallbacks.
3. **Provenance** — every value traces to a source location.
4. **Brand fidelity** — design tokens come from a profile, not guesswork.
5. **Self-verification** — outputs are rendered, inspected, and checked for
   regressions before completion.
6. **Transparency & resilience** — failures are reported honestly and runs
   resume from disk.

> Again: all names, codes, products, analytes, colors, and numbers above are
> **synthetic placeholders** for publication. The real run operated on
> confidential client material that is **not** part of this repository.
