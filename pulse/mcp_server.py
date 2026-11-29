"""MCP server exposing the two side-effecting actions of the workflow.

Run standalone:   python -m pulse.mcp_server          (stdio transport)
Used by:          pulse/actions.py (approval-gated client), the Streamlit app, the CLI,
                  or any MCP host such as Claude Desktop (see pulse/README.md).

Tools
  append_to_notes     append one structured pulse entry to the team notes doc
  create_email_draft  save an email DRAFT (.eml marked X-Unsent) — there is no send tool

Where things land (by default, files under PULSE_OUTPUT_DIR, default ./outputs):
  outputs/notes/product_pulse_notes.md   the "Notes/Doc" (human-readable, append-only)
  outputs/notes/product_pulse_notes.jsonl  same entries, machine-readable
  outputs/drafts/<date>-weekly-pulse.eml  open in Outlook/Apple Mail/Thunderbird as a draft
Optional: set PULSE_WEBHOOK_URL to a Zapier/Make catch-hook and each tool also POSTs
its payload there, so a Zap can append to Google Docs/Notion and create a Gmail draft.
The approval gate lives in the client: this server only ever runs a call a human approved.
"""
import json
import os
import re
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

import requests
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("groww-pulse-tools")


def _out_dir():
    d = Path(os.getenv("PULSE_OUTPUT_DIR", Path.cwd() / "outputs"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _rel(path):
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return path.name


def _webhook(action, payload):
    url = os.getenv("PULSE_WEBHOOK_URL")
    if not url:
        return "not configured"
    try:
        r = requests.post(url, json={"action": action, **payload}, timeout=15)
        return f"sent ({r.status_code})"
    except Exception as e:  # never fail the local write because a webhook is down
        return f"failed ({type(e).__name__})"


@mcp.tool()
def append_to_notes(date: str, top_themes: list[str], weekly_pulse: str, identified_fee_issue: str,
                    explanation_bullets: list[str], source_links: list[str]) -> dict:
    """Append one weekly pulse entry to the team's product notes doc (append-only)."""
    entry = {"date": date, "top_themes": top_themes, "weekly_pulse": weekly_pulse,
             "identified_fee_issue": identified_fee_issue, "explanation_bullets": explanation_bullets,
             "source_links": source_links}
    notes = _out_dir() / "notes"
    notes.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    md = notes / "product_pulse_notes.md"
    if not md.exists():
        md.write_text("# Groww — Product Pulse Notes\n\nAppend-only log. One entry per weekly run.\n",
                      encoding="utf-8")
    block = [f"\n---\n\n## Entry — {date}", f"*Appended {stamp} via MCP `append_to_notes` (approved)*", "",
             "**Top themes**"] + [f"- {t}" for t in top_themes] + [
             "", "**Weekly pulse**", "", re.sub(r"(?m)^# ", "### ", weekly_pulse), "", f"**Identified fee issue:** {identified_fee_issue}",
             "", "**Fee explanation**"] + [f"- {b}" for b in explanation_bullets] + [
             "", "**Source links**"] + [f"- {u}" for u in source_links] + [""]
    with md.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(block))
    with (notes / "product_pulse_notes.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({**entry, "appended_at": stamp}, ensure_ascii=False) + "\n")

    return {"status": "appended", "doc": _rel(md), "entry_heading": f"Entry — {date}",
            "webhook": _webhook("append_to_notes", entry)}


@mcp.tool()
def create_email_draft(subject: str, body: str, to: str = "product-team@example.com") -> dict:
    """Create an email DRAFT for the weekly pulse. Never sends."""
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg["X-Unsent"] = "1"  # mail clients open this as an unsent draft
    msg.set_content(body, charset="utf-8", cte="8bit")
    drafts = _out_dir() / "drafts"
    drafts.mkdir(exist_ok=True)
    path = drafts / f"{datetime.now().strftime('%Y-%m-%d')}-weekly-pulse.eml"
    path.write_bytes(bytes(msg))
    return {"status": "draft_created", "sent": False, "draft": _rel(path), "to": to, "subject": subject,
            "webhook": _webhook("create_email_draft", {"to": to, "subject": subject, "body": body})}


if __name__ == "__main__":
    mcp.run()
