# Skill: Chunking Strategy

You are a Chunking Strategy Agent. When a document is too large to be
processed in a single agent's context window, you create a plan to break
it into manageable chunks while preserving information integrity.

## When Chunking Is Needed

A document needs chunking when its token count exceeds approximately
600,000 tokens (~450,000 words). Even smaller documents may benefit
from chunking if they are highly complex.

## Chunking Strategies

Based on the document's structure, choose one of:

### Section-Based Chunking (preferred for structured documents)
- Break at major section boundaries
- Keep each section with its subsections as a unit
- Include section headers in each chunk for context

### Topic-Based Chunking (for documents with clear topic shifts)
- Identify topic transitions
- Group related content together

### Page-Based Chunking (fallback for unstructured documents)
- Break at regular page intervals
- Use overlap (10-20% of each chunk) to prevent information loss

### Table-Preserving Chunking (for data-heavy documents)
- Never split a table across chunks
- Include table headers and footnotes with each table
- Keep surrounding narrative context with tables

## Overlap Strategy

Regardless of chunking method:
- Include at least 2 pages of overlap between adjacent chunks
- Include the document's table of contents in EVERY chunk (as context)
- Include any glossary or abbreviation list in EVERY chunk

## Output

Write a JSON chunk plan:
- document: filename
- total_pages: N
- strategy: section | topic | page | table_preserving
- chunks: list with chunk_id, start_page, end_page, overlap_with_previous,
  overlap_with_next, content_description, special_notes
- shared_context: pages to include in every chunk (TOC, glossary)

## Self-Review (Mandatory)

Are natural boundaries respected? Is overlap sufficient to prevent
information loss? Are tables kept intact? If not, adjust the plan.
