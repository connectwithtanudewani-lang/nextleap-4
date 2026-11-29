"""Approval-gated MCP client.

plan(run)            -> the exact tool calls we intend to make (shown to a human first)
execute(calls, ok)   -> if ok, connect to the MCP server over stdio and run them;
                        if not ok, run nothing. Either way the decision is logged.

Nothing in this module runs a tool without `approved=True`, and only the UI
button / CLI prompt sets that.
"""
import asyncio
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class ToolCall:
    tool: str
    arguments: dict
    why: str


def plan(run, email_to="product-team@example.com"):
    subject, body = run.email()
    return [
        ToolCall("append_to_notes", run.notes_payload(),
                 "Append this week's pulse + fee explanation to the product notes doc."),
        ToolCall("create_email_draft", {"subject": subject, "body": body, "to": email_to},
                 "Create an email draft (not sent) with the pulse and the support snippet."),
    ]


def _out_dir():
    d = Path(os.getenv("PULSE_OUTPUT_DIR", ROOT / "outputs"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _log(decision, calls, results=None):
    rec = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "decision": decision,
           "tools": [c.tool for c in calls], "results": results}
    with (_out_dir() / "approvals.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


async def _call_all(calls):
    env = {**os.environ, "PULSE_OUTPUT_DIR": str(_out_dir())}
    params = StdioServerParameters(command=sys.executable, args=["-m", "pulse.mcp_server"],
                                   cwd=str(ROOT), env=env)
    out = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            available = {t.name for t in (await session.list_tools()).tools}
            for c in calls:
                if c.tool not in available:
                    out.append({"tool": c.tool, "error": "tool not offered by server"})
                    continue
                res = await session.call_tool(c.tool, c.arguments)
                payload = getattr(res, "structuredContent", None)
                if not payload:
                    text = "".join(getattr(b, "text", "") for b in res.content)
                    try:
                        payload = json.loads(text)
                    except ValueError:
                        payload = {"text": text}
                payload = payload.get("result", payload) if isinstance(payload, dict) else payload
                out.append({"tool": c.tool, "is_error": bool(res.isError), "result": payload})
    return out


def execute(calls, approved):
    if not approved:
        _log("rejected", calls)
        return []
    results = asyncio.run(_call_all(calls))
    _log("approved", calls, results)
    return results


def preview(calls):
    """JSON a human can read before approving."""
    return json.dumps([asdict(c) for c in calls], indent=2, ensure_ascii=False)
