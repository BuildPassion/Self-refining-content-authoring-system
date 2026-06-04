"""
Document Authoring Platform — Entry Point.
Starts the Orchestrator Agent. Everything else is decided by the agent.
Full audit trail captured to workspace audit_trails directory.
"""
import asyncio, sys, json, datetime, os
from pathlib import Path
from dotenv import load_dotenv
from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, ResultMessage, TextBlock
from claude_agent_sdk.types import ToolUseBlock, ToolResultBlock, ThinkingBlock

load_dotenv()

_USE_BEDROCK = os.environ.get("CLAUDE_CODE_USE_BEDROCK") == "1"
if _USE_BEDROCK:
    os.environ.pop("ANTHROPIC_API_KEY", None)
_ORCHESTRATOR_MODEL = "us.anthropic.claude-opus-4-6-v1" if _USE_BEDROCK else "claude-opus-4-6"


def aggregate_pipeline_costs(run_start: datetime.datetime, orchestrator_cost: float) -> dict:
    """Scan all *_results.json files under workspaces/ that were modified during
    this run, sum up sub-agent costs, and produce a definitive cost summary."""
    workspaces_dir = Path("workspaces")
    spawn_runs = []

    if workspaces_dir.exists():
        for results_file in workspaces_dir.rglob("*_results.json"):
            try:
                mtime = datetime.datetime.fromtimestamp(results_file.stat().st_mtime)
                if mtime < run_start:
                    continue
                data = json.loads(results_file.read_text(encoding="utf-8"))
                if "total_cost_usd" not in data or "results" not in data:
                    continue
                agent_breakdown = []
                for r in data.get("results", []):
                    agent_breakdown.append({
                        "id": r.get("id", "unknown"),
                        "cost_usd": round(r.get("cost_usd", 0.0), 4),
                        "success": r.get("success", False),
                    })
                spawn_runs.append({
                    "config": results_file.stem.replace("_results", ""),
                    "file": str(results_file),
                    "cost_usd": round(data["total_cost_usd"], 4),
                    "agents_total": data.get("total_agents", len(agent_breakdown)),
                    "agents_succeeded": data.get("succeeded", 0),
                    "agents_failed": data.get("failed", 0),
                    "agents": agent_breakdown,
                })
            except (json.JSONDecodeError, OSError):
                continue

    total_sub = round(sum(r["cost_usd"] for r in spawn_runs), 4)
    return {
        "computed_at": datetime.datetime.now().isoformat(),
        "run_started_at": run_start.isoformat(),
        "orchestrator_cost_usd": round(orchestrator_cost, 4),
        "spawn_runs": spawn_runs,
        "total_sub_agent_cost_usd": total_sub,
        "total_pipeline_cost_usd": round(orchestrator_cost + total_sub, 4),
    }


async def main():
    skill_path = Path("skills/orchestration.md")
    if not skill_path.exists():
        print(f"Error: orchestration skill not found at {skill_path}")
        sys.exit(1)
    skill_content = skill_path.read_text(encoding="utf-8")
    task_prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else input("Task: ")

    # Determine audit trail location
    audit_dir = Path("workspaces/orchestrator_run/audit_trails")
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_log = []
    msg_counter = 0
    start_time = datetime.datetime.now()

    print(f"\n{'=' * 70}")
    print(f"ORCHESTRATOR STARTING")
    print(f"  Task: {task_prompt[:100]}...")
    print(f"  Model: {_ORCHESTRATOR_MODEL}")
    print(f"  Skill: orchestration.md")
    print(f"  Audit: {audit_dir}")
    print(f"{'=' * 70}\n")

    async for message in query(
        prompt=task_prompt,
        options=ClaudeAgentOptions(
            system_prompt=skill_content,
            model=_ORCHESTRATOR_MODEL,
            cwd=str(Path.cwd()),
            allowed_tools=["Read", "Write", "Edit", "Glob", "Grep", "Bash"],
            max_turns=300,
            max_budget_usd=20.0,
            permission_mode="acceptEdits",
            thinking={"type": "enabled", "budget_tokens": 65536},
            effort="max",
            setting_sources=["project"],
        ),
    ):
        msg_counter += 1
        ts = datetime.datetime.now().isoformat()

        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    text = block.text
                    safe_text = text.encode("ascii", errors="replace").decode("ascii")
                    print(safe_text, end="", flush=True)
                    audit_log.append({"seq": msg_counter, "ts": ts, "type": "text",
                                      "content": text[:1000]})

                elif isinstance(block, ToolUseBlock):
                    input_str = json.dumps(block.input, default=str)[:500]
                    safe_name = block.name.encode("ascii", errors="replace").decode("ascii")
                    safe_input = input_str.encode("ascii", errors="replace").decode("ascii")
                    print(f"\n  >>> TOOL: {safe_name}({safe_input[:80]}...)", flush=True)
                    audit_log.append({"seq": msg_counter, "ts": ts, "type": "tool_use",
                                      "tool": block.name, "tool_use_id": block.id,
                                      "input": input_str})

                elif isinstance(block, ToolResultBlock):
                    content_preview = ""
                    if isinstance(block.content, str):
                        content_preview = block.content[:500]
                    elif isinstance(block.content, list):
                        content_preview = json.dumps(block.content, default=str)[:500]
                    status = "ERROR" if block.is_error else "OK"
                    safe_preview = content_preview.encode("ascii", errors="replace").decode("ascii")
                    print(f"\n  <<< RESULT ({status}): {safe_preview[:80]}...", flush=True)
                    audit_log.append({"seq": msg_counter, "ts": ts, "type": "tool_result",
                                      "tool_use_id": block.tool_use_id,
                                      "is_error": block.is_error,
                                      "content": content_preview})

                elif isinstance(block, ThinkingBlock):
                    preview = block.thinking[:200].encode("ascii", errors="replace").decode("ascii")
                    print(f"\n  [THINKING] {preview}...", flush=True)
                    audit_log.append({"seq": msg_counter, "ts": ts, "type": "thinking",
                                      "thinking": block.thinking[:2000]})

        if isinstance(message, ResultMessage):
            cost = getattr(message, "total_cost_usd", None) or 0.0
            turns = getattr(message, "num_turns", 0)
            session_id = getattr(message, "session_id", "")
            print(f"\n\n{'=' * 70}")
            print(f"ORCHESTRATOR COMPLETE")
            print(f"  Turns: {turns}")
            print(f"  Cost: ${cost:.4f}")
            print(f"  Session: {session_id}")
            print(f"  Duration: {(datetime.datetime.now() - start_time).total_seconds():.1f}s")
            print(f"{'=' * 70}")
            audit_log.append({"seq": msg_counter, "ts": ts, "type": "result",
                              "cost_usd": cost, "num_turns": turns,
                              "session_id": session_id})

    # Write audit trail
    elapsed = (datetime.datetime.now() - start_time).total_seconds()
    orchestrator_cost = 0.0
    for entry in reversed(audit_log):
        if entry.get("type") == "result" and "cost_usd" in entry:
            orchestrator_cost = entry["cost_usd"]
            break

    audit_data = {
        "agent": "orchestrator",
        "model": _ORCHESTRATOR_MODEL,
        "skill": "orchestration.md",
        "task_prompt": task_prompt,
        "started_at": start_time.isoformat(),
        "elapsed_seconds": round(elapsed, 1),
        "total_messages": msg_counter,
        "tool_calls": [e for e in audit_log if e["type"] == "tool_use"],
        "thinking_blocks": [e for e in audit_log if e["type"] == "thinking"],
        "full_log": audit_log,
    }
    audit_file = audit_dir / "orchestrator_audit.json"
    audit_file.write_text(json.dumps(audit_data, indent=2, default=str, ensure_ascii=True))
    print(f"\nAudit trail written to: {audit_file}")

    # Post-hoc cost aggregation
    cost_summary = aggregate_pipeline_costs(start_time, orchestrator_cost)
    cost_file = audit_dir / "pipeline_cost_summary.json"
    cost_file.write_text(json.dumps(cost_summary, indent=2))
    print(f"Cost summary written to: {cost_file}")
    print(f"  Orchestrator: ${cost_summary['orchestrator_cost_usd']:.4f}")
    print(f"  Sub-agents:   ${cost_summary['total_sub_agent_cost_usd']:.4f}")
    print(f"  TOTAL:        ${cost_summary['total_pipeline_cost_usd']:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
