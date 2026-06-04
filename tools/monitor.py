"""
Real-time agent activity monitor.
Watches audit trail files and prints live updates as agents work.

Usage:
    python tools/monitor.py <workspace_dir>
    python tools/monitor.py workspaces/demo

Press Ctrl+C to stop monitoring.
"""
import json, sys, time, os
from pathlib import Path
from datetime import datetime


ICONS = {
    "thinking": "THINK",
    "tool_use": "TOOL ",
    "tool_result": "RSULT",
    "text": "TEXT ",
    "result": "DONE ",
    "error": "ERROR",
}


def sanitize(text: str) -> str:
    """Remove non-ASCII characters that can't be printed on Windows consoles."""
    return text.encode("ascii", errors="replace").decode("ascii")


def format_entry(entry: dict, agent_id: str) -> str:
    """Format a single audit log entry for display."""
    etype = entry.get("type", "?")
    icon = ICONS.get(etype, "?????")
    ts = entry.get("ts", "")
    time_part = ts.split("T")[1][:8] if "T" in ts else ""

    if etype == "thinking":
        preview = sanitize(entry.get("thinking_preview", "")[:120].replace("\n", " "))
        return f"  {time_part} [{icon}] {agent_id}: {preview}..."

    elif etype == "tool_use":
        tool = entry.get("tool", "?")
        inp = sanitize(entry.get("input_preview", "")[:80])
        return f"  {time_part} [{icon}] {agent_id}: {tool}({inp}...)"

    elif etype == "tool_result":
        status = "ERR" if entry.get("is_error") else "OK"
        preview = sanitize(entry.get("content_preview", "")[:60])
        return f"  {time_part} [{ICONS['tool_result']}] {agent_id}: -> {status}: {preview}..."

    elif etype == "text":
        text = sanitize(entry.get("text", "")[:120].replace("\n", " "))
        return f"  {time_part} [{icon}] {agent_id}: {text}..."

    elif etype == "result":
        cost = entry.get("cost_usd", 0)
        turns = entry.get("num_turns", 0)
        return f"  {time_part} [{icon}] {agent_id}: Completed in {turns} turns, ${cost:.4f}"

    elif etype == "error":
        return f"  {time_part} [{icon}] {agent_id}: {sanitize(entry.get('error', '?')[:100])}"

    return f"  {time_part} [{icon}] {agent_id}: {sanitize(json.dumps(entry, default=str)[:100])}"


def print_audit_file(audit_path: Path):
    """Print a complete audit trail in chronological order."""
    data = json.loads(audit_path.read_text(encoding="utf-8"))
    agent_id = data.get("agent_id", audit_path.stem)
    model = data.get("model", "?")
    skill = data.get("skill", "?")
    elapsed = data.get("elapsed_seconds", 0)
    turns = data.get("turns", 0)
    success = data.get("success", False)
    tool_count = len(data.get("tool_calls_made", []))
    think_count = len(data.get("thinking_blocks", []))

    print(f"\n{'=' * 70}")
    print(f"AGENT: {agent_id}")
    print(f"  Model: {model} | Skill: {skill}")
    print(f"  Duration: {elapsed}s | Turns: {turns} | Success: {success}")
    print(f"  Tool calls: {tool_count} | Thinking blocks: {think_count}")
    print(f"{'=' * 70}")

    for entry in data.get("full_log", []):
        print(format_entry(entry, agent_id))


def watch_directory(workspace_dir: str, poll_interval: float = 2.0):
    """Watch for new/updated audit files and print updates."""
    audit_dir = Path(workspace_dir) / "audit_trails"
    if not audit_dir.exists():
        print(f"Audit directory not found: {audit_dir}")
        print("Waiting for it to be created...")

    seen_files = {}
    print(f"\nMonitoring: {audit_dir}")
    print(f"Press Ctrl+C to stop.\n")

    try:
        while True:
            if audit_dir.exists():
                for f in sorted(audit_dir.glob("*_audit.json")):
                    mtime = f.stat().st_mtime
                    if f.name not in seen_files or seen_files[f.name] < mtime:
                        try:
                            print_audit_file(f)
                        except (json.JSONDecodeError, KeyError) as e:
                            print(f"  [WARN] Could not parse {f.name}: {e}")
                        seen_files[f.name] = mtime

            # Also check spawn result files
            spawn_dir = Path(workspace_dir) / "spawn_configs"
            if spawn_dir.exists():
                for f in sorted(spawn_dir.glob("*_results.json")):
                    mtime = f.stat().st_mtime
                    if f.name not in seen_files or seen_files[f.name] < mtime:
                        try:
                            data = json.loads(f.read_text())
                            print(f"\n  SPAWN RESULTS: {f.name}")
                            print(f"    Succeeded: {data.get('succeeded')}/{data.get('total_agents')}")
                            print(f"    Total cost: ${data.get('total_cost_usd', 0):.4f}")
                            for r in data.get("results", []):
                                status = "OK" if r.get("success") else "FAIL"
                                print(f"    [{status}] {r.get('id')} — {r.get('elapsed_seconds')}s")
                        except Exception as e:
                            print(f"  [WARN] Could not parse {f.name}: {e}")
                        seen_files[f.name] = mtime

            time.sleep(poll_interval)
    except KeyboardInterrupt:
        print("\n\nMonitoring stopped.")


def replay(workspace_dir: str):
    """Replay all audit trails from a completed run."""
    audit_dir = Path(workspace_dir) / "audit_trails"
    if not audit_dir.exists():
        print(f"No audit trails found at {audit_dir}")
        return

    files = sorted(audit_dir.glob("*_audit.json"),
                   key=lambda f: json.loads(f.read_text()).get("started_at", ""))
    if not files:
        print("No audit trail files found.")
        return

    print(f"\n{'#' * 70}")
    print(f"# AUDIT TRAIL REPLAY — {len(files)} agent(s)")
    print(f"# Workspace: {workspace_dir}")
    print(f"{'#' * 70}")

    for f in files:
        print_audit_file(f)

    # Summary
    print(f"\n{'=' * 70}")
    print("SUMMARY")
    print(f"{'=' * 70}")
    total_tools = 0
    total_thinks = 0
    total_cost = 0
    for f in files:
        data = json.loads(f.read_text())
        tc = len(data.get("tool_calls_made", []))
        th = len(data.get("thinking_blocks", []))
        total_tools += tc
        total_thinks += th
        total_cost += data.get("cost_usd", 0)
        print(f"  {data['agent_id']}: {tc} tools, {th} thinks, {data['elapsed_seconds']}s")
    print(f"  TOTAL: {total_tools} tool calls, {total_thinks} thinking blocks, ${total_cost:.4f}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python tools/monitor.py <workspace_dir>           # Live monitoring")
        print("  python tools/monitor.py <workspace_dir> --replay  # Replay completed run")
        sys.exit(1)

    ws = sys.argv[1]
    if "--replay" in sys.argv:
        replay(ws)
    else:
        watch_directory(ws)
