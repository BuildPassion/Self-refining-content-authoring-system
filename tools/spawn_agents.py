"""
Spawn multiple Claude agents in parallel.
Usage: python tools/spawn_agents.py <config.json> [--max-concurrent N]

The config file specifies a list of agent invocations. Each agent runs
as an independent query() call. Results are written to the specified
output paths. A summary is written to {config}_results.json.
"""
import asyncio, json, sys, time, datetime, os, platform
from pathlib import Path
from dotenv import load_dotenv
from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, ResultMessage, TextBlock
from claude_agent_sdk.types import ToolUseBlock, ToolResultBlock, ThinkingBlock

load_dotenv()

# Fix Windows encoding issues — force UTF-8 for stdout/stderr
import io
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'buffer'):
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Allow this script to run from within an active Claude Code session.
# The parent CLI sets CLAUDECODE in its env; child processes inherit it
# and the CLI refuses to start if it detects this variable. Since each
# agent here is an intentionally independent session, we clear it.
os.environ.pop("CLAUDECODE", None)

_USE_BEDROCK = os.environ.get("CLAUDE_CODE_USE_BEDROCK") == "1"
if _USE_BEDROCK:
    os.environ.pop("ANTHROPIC_API_KEY", None)
MODEL_MAP = (
    {"opus": "us.anthropic.claude-opus-4-6-v1", "sonnet": "us.anthropic.claude-sonnet-4-6"}
    if _USE_BEDROCK else
    {"opus": "claude-opus-4-6", "sonnet": "claude-sonnet-4-6"}
)


def build_agent_preamble(working_dir: str) -> str:
    os_name = platform.system()
    parts = [
        "## Sub-Agent Rules (auto-injected by spawn_agents.py)",
        "",
        f"**Platform:** {os_name} ({platform.platform()})",
        f"**Working directory:** {working_dir}",
    ]
    if os_name == "Windows":
        parts += [
            "",
            "You are running on Windows. All file paths in your prompt use",
            "Windows-style paths and are already correct. Use them EXACTLY as given.",
            "Do NOT convert paths to Unix-style (e.g., /workspaces/...). When",
            "constructing new paths, use the working directory above as the base.",
        ]
    parts += [
        "",
        "If you need to spawn sub-agents for any part of your work, you MUST use",
        "`python tools/spawn_agents.py <config.json>` — the same mechanism that",
        "launched you. Write a spawn config JSON file, then execute it via Bash.",
        "",
        "Do NOT use the built-in Agent tool (the generic SDK agent spawning tool)",
        "as a substitute. The generic Agent tool does not load skill files as",
        "system prompts, does not create per-agent audit trails, and does not",
        "enforce model/turn/budget constraints. Using it breaks the platform's",
        "traceability and quality guarantees.",
        "",
        "The skills directory is at: `skills/`",
    ]
    return "\n".join(parts)


def build_status_data(progress: dict, idle_threshold_seconds: int = 300) -> dict:
    """Build a status snapshot from the shared progress dict.
    Includes idle detection (Point 3) and a compact summary line."""
    now = datetime.datetime.now()
    agents_status = {}
    completed = running = failed = killed = waiting = 0
    attention_items = []
    total_cost = 0.0

    for agent_id, prog in progress.items():
        st = prog.get("status", "unknown")

        if st == "waiting":
            waiting += 1
            agents_status[agent_id] = {"status": "waiting"}

        elif st == "running":
            running += 1
            started = prog.get("started_at", now)
            elapsed = (now - started).total_seconds()
            last_act = prog.get("last_activity_at", started)
            idle_secs = (now - last_act).total_seconds()

            warning = None
            if idle_secs > idle_threshold_seconds:
                warning = "idle"
                attention_items.append({
                    "id": agent_id, "warning": "idle",
                    "idle_minutes": int(idle_secs / 60),
                    "elapsed_minutes": int(elapsed / 60),
                    "tool_calls": prog.get("tool_calls", 0),
                })

            output_path = prog.get("output_path")
            agents_status[agent_id] = {
                "status": "running",
                "elapsed_seconds": int(elapsed),
                "tool_calls": prog.get("tool_calls", 0),
                "seconds_since_last_activity": int(idle_secs),
                "output_file_exists": bool(
                    output_path and Path(output_path).exists()
                ),
                "warning": warning,
            }

        elif st in ("completed", "failed"):
            if st == "completed":
                completed += 1
            else:
                failed += 1
            total_cost += prog.get("cost_usd", 0.0)
            agents_status[agent_id] = {
                "status": st,
                "elapsed_seconds": int(prog.get("elapsed_seconds", 0)),
                "cost_usd": round(prog.get("cost_usd", 0.0), 4),
                "success": st == "completed",
            }

        elif st == "killed":
            killed += 1
            agents_status[agent_id] = {"status": "killed"}

    total = len(progress)
    parts = [f"{completed + failed + killed}/{total} done"]
    if running:
        parts.append(f"{running} running")
    if failed:
        parts.append(f"{failed} failed")
    if killed:
        parts.append(f"{killed} killed")
    for item in attention_items[:3]:
        parts.append(
            f"warning:{item['warning']}({item['id']},{item['idle_minutes']}min)"
        )
    if total_cost > 0:
        parts.append(f"cost:${total_cost:.2f}")

    return {
        "summary_line": " | ".join(parts),
        "needs_attention": len(attention_items) > 0,
        "attention_items": attention_items,
        "completed": completed,
        "running": running,
        "failed": failed,
        "killed": killed,
        "waiting": waiting,
        "total": total,
        "total_cost_usd": round(total_cost, 4),
        "agents": agents_status,
    }


async def _status_writer(status_path: Path, signal_dir: Path,
                         progress: dict, agent_tasks: dict,
                         idle_threshold: int = 300, interval: int = 30):
    """Background task that periodically writes a status file and checks
    for kill signals. All operations are best-effort -- failures here
    never affect agent execution."""
    try:
        signal_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

    def _write_status():
        try:
            data = build_status_data(progress, idle_threshold)
            status_path.write_text(json.dumps(data, indent=2))
        except OSError:
            pass

    try:
        while True:
            await asyncio.sleep(interval)
            _write_status()

            # Point 4: check for kill signals (<agent_id>.kill files)
            try:
                if signal_dir.exists():
                    for kill_file in signal_dir.glob("*.kill"):
                        agent_id = kill_file.stem
                        if agent_id in agent_tasks and not agent_tasks[agent_id].done():
                            agent_tasks[agent_id].cancel()
                            print(f"  [KILL SIGNAL] {agent_id}")
                        try:
                            kill_file.unlink()
                        except OSError:
                            pass
            except OSError:
                pass

    except asyncio.CancelledError:
        _write_status()


async def run_one_agent(spec: dict, skills_dir: Path,
                        audit_dir: Path | None = None,
                        progress: dict | None = None) -> dict:
    skill_path = skills_dir / f"{spec['skill']}.md"
    system_prompt = skill_path.read_text(encoding="utf-8")
    cwd = spec.get("working_dir", str(Path.cwd()))
    system_prompt += "\n\n---\n\n" + build_agent_preamble(cwd)
    if spec.get("extra_system_context"):
        system_prompt += "\n\n---\n\n" + spec["extra_system_context"]

    opts_kwargs = dict(
        system_prompt=system_prompt,
        model=MODEL_MAP.get(spec.get("model", "opus"), spec["model"]),
        cwd=spec.get("working_dir", str(Path.cwd())),
        allowed_tools=["Read", "Write", "Edit", "Glob", "Grep", "Bash"],
        max_turns=spec.get("max_turns", 150),
        permission_mode="acceptEdits",
        thinking={"type": "enabled", "budget_tokens": 65536},
        effort="max",
        setting_sources=["project"],
    )
    if spec.get("max_budget_usd") is not None:
        opts_kwargs["max_budget_usd"] = spec["max_budget_usd"]
    options = ClaudeAgentOptions(**opts_kwargs)

    final_text, cost, turns, success = "", 0.0, 0, False
    killed = False
    audit_log = []
    msg_counter = 0
    tool_call_count = 0
    start_time = time.time()
    agent_id = spec["id"]

    try:
        async for msg in query(prompt=spec["prompt"], options=options):
            msg_counter += 1
            ts = datetime.datetime.now().isoformat()

            if isinstance(msg, AssistantMessage):
                for b in msg.content:
                    # Update progress on any activity
                    if progress is not None and agent_id in progress:
                        progress[agent_id]["last_activity_at"] = (
                            datetime.datetime.now()
                        )

                    if isinstance(b, TextBlock):
                        final_text += b.text
                        entry = {"seq": msg_counter, "ts": ts, "type": "text",
                                 "text": b.text[:500]}
                        audit_log.append(entry)
                        if audit_dir:
                            print(f"  [{agent_id}] TEXT: {b.text[:120]}...")

                    elif isinstance(b, ToolUseBlock):
                        tool_call_count += 1
                        input_preview = json.dumps(b.input, default=str)[:300]
                        entry = {"seq": msg_counter, "ts": ts, "type": "tool_use",
                                 "tool": b.name, "tool_use_id": b.id,
                                 "input_preview": input_preview}
                        audit_log.append(entry)
                        if progress is not None and agent_id in progress:
                            progress[agent_id]["tool_calls"] = tool_call_count
                        if audit_dir:
                            print(f"  [{agent_id}] TOOL CALL: {b.name}({input_preview[:80]}...)")

                    elif isinstance(b, ToolResultBlock):
                        content_preview = ""
                        if isinstance(b.content, str):
                            content_preview = b.content[:200]
                        elif isinstance(b.content, list):
                            content_preview = json.dumps(b.content, default=str)[:200]
                        entry = {"seq": msg_counter, "ts": ts, "type": "tool_result",
                                 "tool_use_id": b.tool_use_id,
                                 "is_error": b.is_error,
                                 "content_preview": content_preview}
                        audit_log.append(entry)
                        if audit_dir:
                            status = "ERROR" if b.is_error else "OK"
                            print(f"  [{agent_id}] TOOL RESULT ({status}): {content_preview[:80]}...")

                    elif isinstance(b, ThinkingBlock):
                        entry = {"seq": msg_counter, "ts": ts, "type": "thinking",
                                 "thinking_preview": b.thinking[:500]}
                        audit_log.append(entry)
                        if audit_dir:
                            print(f"  [{agent_id}] THINKING: {b.thinking[:120]}...")

            if isinstance(msg, ResultMessage):
                cost = getattr(msg, "total_cost_usd", None) or 0.0
                turns = getattr(msg, "num_turns", 0)
                entry = {"seq": msg_counter, "ts": ts, "type": "result",
                         "cost_usd": cost, "num_turns": turns}
                audit_log.append(entry)

        success = True
    except asyncio.CancelledError:
        killed = True
        final_text = "KILLED: Agent terminated by orchestrator signal"
        audit_log.append({"seq": msg_counter + 1, "type": "killed",
                          "ts": datetime.datetime.now().isoformat()})
    except Exception as e:
        final_text = f"ERROR: {e}"
        audit_log.append({"seq": msg_counter + 1, "type": "error", "error": str(e)})

    elapsed = time.time() - start_time

    if audit_dir:
        audit_dir.mkdir(parents=True, exist_ok=True)
        audit_file = audit_dir / f"{agent_id}_audit.json"
        audit_data = {
            "agent_id": agent_id,
            "skill": spec["skill"],
            "model": opts_kwargs["model"],
            "started_at": datetime.datetime.fromtimestamp(start_time).isoformat(),
            "elapsed_seconds": round(elapsed, 1),
            "total_messages": msg_counter,
            "cost_usd": cost,
            "turns": turns,
            "success": success,
            "killed": killed,
            "tool_calls_made": [e for e in audit_log if e["type"] == "tool_use"],
            "thinking_blocks": [e for e in audit_log if e["type"] == "thinking"],
            "full_log": audit_log,
        }
        audit_file.write_text(json.dumps(audit_data, indent=2, default=str))

    return {"id": agent_id, "success": success, "cost_usd": cost,
            "turns": turns, "elapsed_seconds": round(elapsed, 1),
            "output_path": spec.get("output_path"),
            "killed": killed,
            "error": None if success else final_text}


async def main(config_path: str, max_concurrent: int = 8, audit_dir: str | None = None):
    config = json.loads(Path(config_path).read_text())
    specs = config["agents"]
    max_concurrent = config.get("max_concurrent", max_concurrent)
    skills_dir = Path(config.get("skills_dir", "skills"))
    a_dir = Path(audit_dir) if audit_dir else (Path(config.get("audit_dir", "")) if config.get("audit_dir") else None)
    sem = asyncio.Semaphore(max_concurrent)

    progress = {}
    agent_tasks = {}

    async def bounded(spec):
        progress[spec["id"]] = {
            "status": "waiting",
            "output_path": spec.get("output_path"),
            "tool_calls": 0,
        }
        try:
            async with sem:
                now = datetime.datetime.now()
                progress[spec["id"]].update({
                    "status": "running",
                    "started_at": now,
                    "last_activity_at": now,
                })
                print(f"[START] {spec['id']}")
                result = await run_one_agent(
                    spec, skills_dir, audit_dir=a_dir, progress=progress
                )
                st = "OK" if result["success"] else "FAIL"
                print(f"[{st}] {spec['id']} — ${result['cost_usd']:.2f} in {result['elapsed_seconds']}s")
                progress[spec["id"]].update({
                    "status": "completed" if result["success"] else "failed",
                    "cost_usd": result.get("cost_usd", 0.0),
                    "elapsed_seconds": result.get("elapsed_seconds", 0),
                    "error": result.get("error"),
                })
                return result
        except asyncio.CancelledError:
            elapsed = 0.0
            started = progress[spec["id"]].get("started_at")
            if started:
                elapsed = (datetime.datetime.now() - started).total_seconds()
            progress[spec["id"]]["status"] = "killed"
            print(f"[KILLED] {spec['id']} — terminated after {elapsed:.0f}s")
            return {
                "id": spec["id"], "success": False, "cost_usd": 0.0,
                "turns": 0, "elapsed_seconds": round(elapsed, 1),
                "output_path": spec.get("output_path"), "killed": True,
                "error": "KILLED: Agent terminated by orchestrator signal",
            }

    # Create tasks explicitly so we have handles for kill signals
    tasks = [asyncio.create_task(bounded(s)) for s in specs]
    for i, s in enumerate(specs):
        agent_tasks[s["id"]] = tasks[i]

    # Start the status writer (Points 1, 3, 4)
    status_path = Path(config_path.replace(".json", "_status.json"))
    signal_dir = Path(config_path.replace(".json", "_signals"))
    idle_threshold = config.get("idle_threshold_seconds", 300)
    status_interval = config.get("status_interval_seconds", 30)

    writer_task = asyncio.create_task(
        _status_writer(status_path, signal_dir, progress, agent_tasks,
                       idle_threshold, status_interval)
    )

    # Wait for all agent tasks (same semantics as original asyncio.gather)
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Shut down the status writer
    writer_task.cancel()
    try:
        await writer_task
    except asyncio.CancelledError:
        pass

    clean_results = []
    for r in results:
        if isinstance(r, Exception):
            clean_results.append({"success": False, "error": str(r)})
        else:
            clean_results.append(r)

    summary = {"total_agents": len(specs),
               "succeeded": sum(1 for r in clean_results if r.get("success")),
               "failed": sum(1 for r in clean_results if not r.get("success")),
               "total_cost_usd": sum(r.get("cost_usd", 0) for r in clean_results),
               "results": clean_results}
    out = config_path.replace(".json", "_results.json")
    Path(out).write_text(json.dumps(summary, indent=2))
    print(f"\nSummary: {summary['succeeded']}/{summary['total_agents']} succeeded, "
          f"${summary['total_cost_usd']:.2f} total cost")
    print(f"Results written to: {out}")


if __name__ == "__main__":
    mc = 8
    ad = None
    if "--max-concurrent" in sys.argv:
        mc = int(sys.argv[sys.argv.index("--max-concurrent") + 1])
    if "--audit-dir" in sys.argv:
        ad = sys.argv[sys.argv.index("--audit-dir") + 1]
    asyncio.run(main(sys.argv[1], mc, audit_dir=ad))
