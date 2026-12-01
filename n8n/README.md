# Review Pulse in n8n

The same Milestone 5 workflow as `pulse_app.py`, rebuilt as an importable n8n flow. Reviews go in; you approve by email; then the entry lands in a real **Google Doc** and the update becomes a real **Gmail draft**.

![Workflow in the n8n editor](workflow_canvas.png)

```
Run now / Every Monday 9 AM
  → Config (CSV URL, weeks, Doc URL, emails)
  → Fetch reviews CSV                         public CSV in this repo (111 Groww Play Store reviews)
  → Review intelligence        [Code]         5 themes, top 3, 3 verbatim quotes, fee confusion → DP charge
  → Pulse + fee explainer      [Code]         ≤250-word pulse + 6-bullet explainer, 2 Groww links, Last checked
  → Polish pulse (LLM)  ← Groq Chat Model     optional rewrite of the pulse
  → Guardrail + package        [Code]         keeps the LLM text only if quotes/headings intact, no new numbers,
                                              no links, ≤250 words; otherwise uses the rules draft
  → Ask for approval           [Gmail · Send and Wait]   ⏸ workflow pauses here
  → Approved? ── yes → Append to notes doc [Google Docs] → Create Gmail draft [never sent] → Done
              └─ no  → Rejected: nothing written
```

## Import and run (about 5 minutes)

1. In n8n: **Workflows → ⋯ → Import from File** and pick [`groww_review_pulse.workflow.json`](groww_review_pulse.workflow.json).
2. Create an empty Google Doc (e.g. "Groww — Product Pulse Notes") and copy its URL.
3. Open **Config** and set `notesDocUrl` (that URL), `approverEmail` (you), and `emailTo` (who the draft is addressed to).
4. Connect credentials on the 4 nodes marked with a red triangle:
   - **Ask for approval** and **Create Gmail draft** → Gmail OAuth2
   - **Append to notes doc** → Google Docs OAuth2
   - **Groq Chat Model** → Groq API key (free at console.groq.com). No key? Right-click **Polish pulse (LLM)** → *Deactivate*; the rules-based pulse is used.
5. Click **Execute workflow**. An email titled *Approve: Groww weekly pulse…* arrives with both planned actions and a full preview. Click **Approve & run** (or **Reject**).
6. Check the Google Doc (new entry at the end) and Gmail → **Drafts**. Screenshot both for the submission.

Tested on n8n 2.49.9 (current n8n Cloud line). Older self-hosted versions need the *Send and Wait* Gmail operation and LLM Chain v1.7.

## Where the approval happens

**Ask for approval** uses Gmail's *Send and Wait for Response* in *Approve and Disapprove* mode. The execution stops there, for up to 3 days, until you click a button in the email. Only **Approve & run** reaches the Google Docs and Gmail-draft nodes. **Reject** ends on a no-op, so nothing is written. Every decision is kept in n8n's **Executions** tab.

## What was verified

- The workflow imports cleanly into n8n 2.49.9, and all 15 nodes resolve. The only issue markers are the 4 credential slots.
- The analysis path ran inside n8n: fetching the CSV from GitHub, both Code nodes, the LLM node with no key (it errors and the run continues), and the guardrail. Its pulse, explainer and notes payload are **byte-for-byte identical** to the Python app's output.
- The guardrail accepts a clean LLM rewrite. It rejects one that edits a quote or adds a number.
- Not run here, because they need your Google account: the approval email, the Doc append and the draft. They use n8n's standard Gmail and Google Docs nodes.

## Editing the logic

The Code nodes are generated, so don't hand-edit the JSON. Change `pulse/*.py` (themes, fee facts) or `n8n/src/*.js`, then run:

```bash
python n8n/build_workflow.py      # regenerates n8n/src/tables.json and the workflow JSON
```

To analyse a different review set, point `csvUrl` in **Config** at any CSV with the columns `review_id, date, rating, text` (and optionally `helpful_count`).
