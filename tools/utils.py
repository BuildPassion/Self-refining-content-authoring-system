"""Shared utilities for the document authoring platform."""
import re
from pathlib import Path


def estimate_tokens(text: str) -> int:
    """Estimate token count from text. Rough heuristic: ~1.3 tokens per word."""
    word_count = len(text.split())
    return int(word_count * 1.3)


def estimate_tokens_from_file(file_path: str) -> int:
    """Estimate token count from a file."""
    text = Path(file_path).read_text(encoding="utf-8")
    return estimate_tokens(text)


def needs_chunking(file_path: str, threshold_tokens: int = 600_000) -> bool:
    """Check if a file exceeds the chunking threshold."""
    return estimate_tokens_from_file(file_path) > threshold_tokens


def safe_filename(name: str) -> str:
    """Convert a string to a safe filename."""
    return re.sub(r'[^\w\-.]', '_', name).strip('_')


def ensure_dir(path: str) -> Path:
    """Create directory if it doesn't exist, return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
