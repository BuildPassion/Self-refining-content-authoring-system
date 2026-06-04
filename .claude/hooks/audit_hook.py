"""
Unified audit hook for all Claude Code lifecycle events.
Reads JSON from stdin, appends a structured entry to the audit JSONL file.
Called by Claude Code via .claude/settings.json hook definitions.

Usage (by Claude Code, not by humans):
  echo '{"tool_name":"Read",...}' | python .claude/hooks/audit_hook.py <event_type>
"""
import sys
import json
import os
from datetime import datetime
from pathlib import Path

AUDIT_DIR = Path(os.environ.get(
    "AUTHORING_AUDIT_DIR",
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                 "workspaces", "orchestrator_run", "audit_trails")
))
AUDIT_FILE = AUDIT_DIR / "hooks_audit.jsonl"


def main():
    event_type = sys.argv[1] if len(sys.argv) > 1 else "unknown"

    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return
        input_data = json.loads(raw)
    except (json.JSONDecodeError, EOFError):
        return

    entry = {
        "ts": datetime.now().isoformat(),
        "event": event_type,
        "session_id": input_data.get("session_id", ""),
    }

    agent_id = input_data.get("agent_id")
    agent_type = input_data.get("agent_type")
    if agent_id:
        entry["agent_id"] = agent_id
    if agent_type:
        entry["agent_type"] = agent_type

    if event_type == "PreToolUse":
        entry["tool"] = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})
        entry["tool_input_preview"] = json.dumps(tool_input, default=str)[:500]

    elif event_type == "PostToolUse":
        entry["tool"] = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})
        entry["tool_input_preview"] = json.dumps(tool_input, default=str)[:300]
        tool_response = input_data.get("tool_response")
        if tool_response is not None:
            resp_str = json.dumps(tool_response, default=str) if not isinstance(tool_response, str) else tool_response
            entry["tool_response_preview"] = resp_str[:500]

    elif event_type == "PostToolUseFailure":
        entry["tool"] = input_data.get("tool_name", "")
        entry["tool_input_preview"] = json.dumps(input_data.get("tool_input", {}), default=str)[:300]
        entry["error"] = input_data.get("error", "")

    elif event_type == "SubagentStart":
        entry["subagent_id"] = input_data.get("agent_id", "")
        entry["subagent_type"] = input_data.get("agent_type", "")

    elif event_type == "SubagentStop":
        entry["subagent_id"] = input_data.get("agent_id", "")
        entry["subagent_type"] = input_data.get("agent_type", "")
        entry["transcript_path"] = input_data.get("agent_transcript_path", "")

    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    with open(AUDIT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
