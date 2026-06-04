"""Execute a python-pptx generation script.

Usage: python tools/generate_pptx.py <script.py>

The script.py should be a Python file that uses python-pptx to create
or modify a .pptx file. This utility runs it and captures output.
Parallel to the existing generate_docx.py for Word documents.
"""
import sys
import subprocess


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tools/generate_pptx.py <script.py>")
        sys.exit(1)
    result = subprocess.run(
        [sys.executable, sys.argv[1]],
        capture_output=True, text=True
    )
    print(result.stdout)
    if result.returncode != 0:
        print(f"ERROR: {result.stderr}", file=sys.stderr)
        sys.exit(result.returncode)
