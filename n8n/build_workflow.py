"""Build n8n/groww_review_pulse.workflow.json from the tested JS in n8n/src/.

Run:  python n8n/build_workflow.py
The JS nodes get the same theme/fee tables as the Python app (n8n/src/tables.json,
regenerated here from pulse/), so the n8n flow and the Streamlit app can't drift.
"""
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulse import fees, report, themes  # noqa: E402

SRC = ROOT / "n8n" / "src"
OUT = ROOT / "n8n" / "groww_review_pulse.workflow.json"
CSV_URL = ("https://raw.githubusercontent.com/connectwithtanudewani-lang/nextleap-4/main/"
           "data/reviews_groww_playstore.csv")

tables = {
    "THEMES": {k: {"label": lab, "patterns": [[p, w] for p, w in pats.items()]}
               for k, (lab, pats) in themes.THEMES.items()},
    "THEME_ORDER": themes.THEME_ORDER,
    "FEE_TYPES": {k: {"label": v["label"], "patterns": v["patterns"]} for k, v in fees.FEE_TYPES.items()},
    "CONFUSION_CUES": fees.CONFUSION_CUES.pattern,
    "ACTIONS": report.ACTIONS, "FEE_ACTION": report.FEE_ACTION, "SHORT": report.SHORT,
    "FEE_FACTS": fees.FEE_FACTS, "SOURCES": fees.SOURCES, "LAST_CHECKED": fees.LAST_CHECKED,
}
(SRC / "tables.json").write_text(json.dumps(tables, ensure_ascii=False, indent=1), encoding="utf-8")
TJS = json.dumps(tables, ensure_ascii=False)


def js(name):
    return (SRC / name).read_text(encoding="utf-8").replace("/*TABLES*/ null", TJS)


def nid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "groww-review-pulse/" + name))


nodes = []


def node(name, type_, version, pos, params, **extra):
    n = {"parameters": params, "id": nid(name), "name": name, "type": type_,
         "typeVersion": version, "position": pos, **extra}
    nodes.append(n)
    return n


def sticky(name, pos, w, h, content, color=None):
    p = {"content": content, "height": h, "width": w}
    if color:
        p["color"] = color
    node(name, "n8n-nodes-base.stickyNote", 1, pos, p)


# ---------------- sticky notes ----------------
sticky("Note: overview", [-660, -300], 520, 400,
       "## Groww Review Pulse (Milestone 5)\n"
       "Public Play Store reviews → **weekly product pulse** + **fee explainer** → "
       "**human approval** → append to Google Doc + create Gmail draft.\n\n"
       "**Set up (5 min)**\n"
       "1. Open **Config** and paste your Google Doc URL and emails.\n"
       "2. Connect credentials on: **Groq Chat Model**, **Ask for approval**, **Create Gmail draft** (Gmail OAuth2), "
       "**Append to notes doc** (Google Docs OAuth2).\n"
       "3. Click **Test workflow**. Approve from the email you receive.\n\n"
       "No Groq key? Disable **Polish pulse (LLM)**: the rules-based pulse is used.\n\n"
       "Same logic as the repo's Python app: "
       "github.com/connectwithtanudewani-lang/nextleap-4", "7")
sticky("Note: step 1", [140, -120], 440, 220,
       "### Step 1 · Review intelligence\n"
       "CSV → last 12 weeks → **5 themes** (weighted keyword taxonomy) → ranked by 1–3★ volume → "
       "**top 3** → **3 verbatim quotes** → **fee confusion** (review names a fee AND says it was "
       "hidden/unclear). This run finds the **DP charge on selling shares**.")
sticky("Note: steps 2-3", [620, -120], 600, 220,
       "### Steps 2–3 · Pulse + explainer\n"
       "Rules draft (≤250 words, always valid) → optional **LLM polish** → **guardrail** keeps the LLM "
       "version only if headings + quotes are intact, no new numbers, no links, ≤250 words.\n"
       "Fee explainer = 6 checked facts from Groww's pricing + help pages, 2 links, *Last checked*. "
       "The LLM never writes a fee number.")
sticky("Note: approval", [1380, -120], 720, 220,
       "### Approval gate (the MCP-style step)\n"
       "**Ask for approval** emails you both planned actions + a full preview and **pauses the workflow**. "
       "Nothing is written until you click **Approve & run**.\n"
       "✅ Approve → append entry to the Google Doc → create Gmail **draft** (never sent).\n"
       "❌ Reject → nothing is written.", "4")

# ---------------- nodes ----------------
manual = node("Run now", "n8n-nodes-base.manualTrigger", 1, [-560, 220], {})
sched = node("Every Monday 9 AM", "n8n-nodes-base.scheduleTrigger", 1.2, [-560, 420],
             {"rule": {"interval": [{"field": "weeks", "triggerAtDay": [1], "triggerAtHour": 9}]}})


def a(name, value, type_="string"):
    return {"id": nid("cfg-" + name), "name": name, "value": value, "type": type_}


cfg = node("Config", "n8n-nodes-base.set", 3.4, [-320, 320], {
    "assignments": {"assignments": [
        a("csvUrl", CSV_URL),
        a("weeks", 12, "number"),
        a("notesDocUrl", "https://docs.google.com/document/d/PASTE_YOUR_DOC_ID/edit"),
        a("emailTo", "product-team@example.com"),
        a("approverEmail", "you@example.com"),
        a("runDate", "={{ $now.toISODate() }}"),
    ]},
    "options": {},
})
fetch = node("Fetch reviews CSV", "n8n-nodes-base.httpRequest", 4.2, [-100, 320], {
    "url": "={{ $json.csvUrl }}",
    "options": {"response": {"response": {"responseFormat": "text", "outputPropertyName": "data"}}},
})
s1 = node("Review intelligence", "n8n-nodes-base.code", 2, [220, 320],
          {"jsCode": js("step1_review_intelligence.js")})
s2 = node("Pulse + fee explainer", "n8n-nodes-base.code", 2, [460, 320],
          {"jsCode": js("step23_pulse_explainer.js")})
llm = node("Polish pulse (LLM)", "@n8n/n8n-nodes-langchain.chainLlm", 1.7, [780, 320],
           {"promptType": "define", "text": "={{ $json.llm_prompt }}"},
           onError="continueRegularOutput")
groq = node("Groq Chat Model", "@n8n/n8n-nodes-langchain.lmChatGroq", 1, [800, 540],
            {"model": "llama-3.3-70b-versatile", "options": {"temperature": 0.2}})
val = node("Guardrail + package", "n8n-nodes-base.code", 2, [1140, 320],
           {"jsCode": js("validate_and_package.js")})
ask = node("Ask for approval", "n8n-nodes-base.gmail", 2.1, [1440, 320], {
    "operation": "sendAndWait",
    "sendTo": "={{ $('Config').first().json.approverEmail }}",
    "subject": "=Approve: Groww weekly pulse + DP-charge explainer ({{ $json.run_date }})",
    "message": "={{ $json.approval_message }}",
    "approvalOptions": {"values": {"approvalType": "double", "approveLabel": "Approve & run",
                                   "disapproveLabel": "Reject"}},
    "options": {"limitWaitTime": {"values": {"limitType": "afterTimeInterval", "resumeAmount": 3,
                                             "resumeUnit": "days"}}},
}, webhookId=nid("ask-webhook"))
iff = node("Approved?", "n8n-nodes-base.if", 2.2, [1680, 320], {
    "conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
        "conditions": [{"id": nid("cond-approved"), "leftValue": "={{ $json.data.approved }}",
                        "rightValue": "", "operator": {"type": "boolean", "operation": "true",
                                                       "singleValue": True}}],
        "combinator": "and"},
    "options": {},
})
doc = node("Append to notes doc", "n8n-nodes-base.googleDocs", 2, [1940, 200], {
    "operation": "update",
    "documentURL": "={{ $('Config').first().json.notesDocUrl }}",
    "actionsUi": {"actionFields": [{"action": "insert",
                                    "text": "={{ $('Guardrail + package').first().json.doc_text }}"}]},
})
draft = node("Create Gmail draft", "n8n-nodes-base.gmail", 2.1, [2180, 200], {
    "resource": "draft",
    "subject": "={{ $('Guardrail + package').first().json.email_subject }}",
    "emailType": "text",
    "message": "={{ $('Guardrail + package').first().json.email_body }}",
    "options": {"sendTo": "={{ $('Config').first().json.emailTo }}"},
})
done = node("Done", "n8n-nodes-base.set", 3.4, [2420, 200], {
    "assignments": {"assignments": [
        {"id": nid("done-status"), "name": "status", "value": "approved: doc entry appended, Gmail draft created (not sent)", "type": "string"},
        {"id": nid("done-draft"), "name": "draft_id", "value": "={{ $json.id }}", "type": "string"},
        {"id": nid("done-pulse-mode"), "name": "pulse_written_by", "value": "={{ $('Guardrail + package').first().json.pulse_mode }}", "type": "string"},
    ]},
    "options": {},
})
rej = node("Rejected: nothing written", "n8n-nodes-base.noOp", 1, [1940, 440], {})


def link(src, dst, kind="main", out=0):
    conns.setdefault(src["name"], {}).setdefault(kind, [])
    lst = conns[src["name"]][kind]
    while len(lst) <= out:
        lst.append([])
    lst[out].append({"node": dst["name"], "type": kind, "index": 0})


conns = {}
link(manual, cfg)
link(sched, cfg)
link(cfg, fetch)
link(fetch, s1)
link(s1, s2)
link(s2, llm)
link(groq, llm, "ai_languageModel")
link(llm, val)
link(val, ask)
link(ask, iff)
link(iff, doc, out=0)
link(iff, rej, out=1)
link(doc, draft)
link(draft, done)

wf = {
    "name": "Groww Review Pulse — weekly pulse + fee explainer (approval-gated)",
    "nodes": nodes,
    "connections": conns,
    "pinData": {},
    "settings": {"executionOrder": "v1"},
    "meta": {"templateCredsSetupCompleted": False},
    "tags": [],
}
OUT.write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)} · {len(nodes)} nodes")
