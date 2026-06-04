"""Execute a python-docx generation script."""
import sys, subprocess


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tools/generate_docx.py <script.py>")
        sys.exit(1)
    result = subprocess.run([sys.executable, sys.argv[1]], capture_output=True, text=True)
    print(result.stdout)
    if result.returncode != 0:
        print(f"ERROR: {result.stderr}", file=sys.stderr)
        sys.exit(result.returncode)
