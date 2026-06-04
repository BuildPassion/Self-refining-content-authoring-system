# Document Authoring Platform

An agent-driven platform for authoring long-form documents and visual assets
(slide decks, figures) from source material. An orchestrator agent plans the
work and spawns specialized sub-agents that follow reusable **skills**
(generic methodology) and call deterministic **tools** for extraction,
generation, and verification.

> This repository contains **source code and generic methodology only**. It
> intentionally excludes all data, knowledge bases, samples, test fixtures,
> run outputs, generated documents, and secrets. See `.gitignore`.

## Architecture

- **`main.py`** — entry point. Starts the Orchestrator Agent, which decides how
  to break a task into sub-agents. Captures a full audit trail per run.
- **`skills/`** — Markdown skill files defining *how* an agent performs a task
  (orchestration, source analysis, section authoring, visual analysis, quality
  review, etc.). These are document-type-agnostic methodology.
- **`tools/`** — deterministic Python tools the agents call:
  - Extraction: `extract_pdf.py`, `extract_docx.py`, `extract_images.py`,
    `extract_pptx_style.py`
  - Generation: `generate_docx.py`, `generate_pptx.py`, `render_slides.py`,
    `figure_to_emf.py`, `crop_figure.py`
  - Orchestration & support: `spawn_agents.py`, `monitor.py`, `verify_math.py`,
    `utils.py`
- **`.claude/`** — agent hook configuration that writes an audit trail around
  every tool call.
- **`.cursor/rules/`** — engineering principles for evolving the system
  (skills vs. knowledge-base boundary, etc.).

## Setup

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Unix:    source .venv/bin/activate
pip install -r requirements.txt
```

Then configure credentials:

```bash
cp .env.example .env
# edit .env with your own values
```

The platform can run against either Amazon Bedrock (`CLAUDE_CODE_USE_BEDROCK=1`
plus AWS credentials) or the Anthropic API (`ANTHROPIC_API_KEY`).

## Usage

```bash
python main.py "Author the Introduction section from the sources in ./workspaces/<run>"
```

The orchestrator creates a workspace under `workspaces/` (git-ignored), writes
intermediate artifacts and audit trails there, and reports a per-run cost
summary.

## Knowledge base

Document-type-specific conventions (e.g. profiles, corrections, style samples)
live in a separate, **non-public** knowledge base that is deliberately not part
of this repository. The code expects to read it from a local `knowledge_base/`
directory at runtime, which is git-ignored.
