# Review Pulse — Groww reviews → product pulse → fee explainer → MCP

**Milestone 5** · Product track: **Groww** (same as Milestones 1–4) · **Live app:** https://nextleap-5-groww-review-pulse.streamlit.app/

Public Play Store reviews go in. Out come a ≤250-word weekly product pulse for the product team, a facts-only explainer for the fee users keep misreading, and — only after a human approves — an entry appended to the team notes doc and an email draft, both via MCP tool calls.

## What the reviews said (this run)

**111 Google Play reviews, 7 Sep – 25 Nov 2026** (12-week window), clustered into 5 themes and ranked by how many 1–3★ reviews each holds:

| Rank | Theme | Reviews | 1–3★ | Avg |
|---|---|---|---|---|
| 1 | App stability, bugs & order execution | 40 | 36 | 2.0★ |
| 2 | Payments, withdrawals & fund transfers | 19 | 17 | 1.8★ |
| 3 | Customer support & ticket resolution | 15 | 14 | 1.3★ |
| 4 | Charges & fee transparency | 14 | 13 | 1.8★ |
| 5 | Feature requests & UX polish | 23 | 4 | 4.2★ |

**Fee issue identified: the DP charge (and other sell-side deductions) on selling shares.** 5 reviews name it and say it wasn't shown or wasn't clear before it was deducted — e.g. users who sold at a profit and received less than they put in, or who were told "check the contract note". Brokerage was mentioned more often (9) but mostly as "too high", which is a pricing complaint, not confusion. **No review mentions mutual fund exit load**, so we didn't use the brief's example — the explainer follows the data.

Outputs from this run: [`outputs/weekly_pulse.md`](outputs/weekly_pulse.md) · [`outputs/fee_explainer.md`](outputs/fee_explainer.md) · [`outputs/notes/product_pulse_notes.md`](outputs/notes/product_pulse_notes.md) · [`outputs/drafts/2026-11-29-weekly-pulse.eml`](outputs/drafts/2026-11-29-weekly-pulse.eml) · [`outputs/email_draft.txt`](outputs/email_draft.txt)

**Also available as an n8n workflow:** [`n8n/`](n8n/README.md). Import one JSON and approve from your inbox; it writes to a real Google Doc and creates a real Gmail draft.

## How it works

```
data/reviews_groww_playstore.csv  (public reviews, names dropped, PII scrubbed on load)
  └─ Step 1  Review intelligence                                   pulse/themes.py, pulse/fees.py
       5-theme taxonomy, weighted keyword scoring → 1 theme per review (TF-IDF terms shown per theme)
       rank by 1–3★ volume → top 3 · 1 verbatim quote per top theme (most-upvoted critical review)
       fee detection = names a fee AND a confusion cue ("not shown", "hidden", "contract note"…)
  └─ Step 2  Weekly pulse (≤250 words, asserted)                    pulse/report.py
       rules draft always; optional Groq/Gemini polish is rejected if it changes a quote,
       adds a number, adds a link, drops a section or runs over 250 words   pulse/llm_writer.py
  └─ Step 3  Fee explainer (≤6 bullets, 2 official links, Last checked)   pulse/fees.py
       facts read off Groww's pricing + help pages and stored — the LLM never writes a fee number
  └─ Step 4  MCP, approval-gated                                    pulse/actions.py → pulse/mcp_server.py
       plan → human sees both calls + payloads → Approve / Reject → stdio MCP client calls the server
       append_to_notes      → outputs/notes/product_pulse_notes.md (+ .jsonl)
       create_email_draft   → outputs/drafts/<date>-weekly-pulse.eml  (X-Unsent: 1 — opens as a draft; no send tool exists)
       optional PULSE_WEBHOOK_URL → same payloads to a Zapier/Make hook (→ Google Docs / Gmail draft)
       every decision logged in outputs/approvals.jsonl
```

**Why rules first, LLM optional.** Same reasoning as Milestone 4: the same CSV always yields the same pulse, every theme assignment can be explained by the words that matched, and the app works with no API key. The LLM only polishes prose inside hard checks.

## Where MCP approval happens

1. **Streamlit app, step 04** — both queued tool calls are shown (the notes entry as JSON, the email's to/subject/body). Nothing runs until you tick *I've reviewed both actions* and press **Approve & run**. **Reject** runs nothing and logs the decision.
2. **CLI** — `python -m scripts.run_pulse` prints the plan and asks `Approve these 2 MCP actions? [y/N]`.
3. **Any MCP host** (e.g. Claude Desktop) — add the server and the host's own tool-approval prompt is the gate:
   ```json
   { "mcpServers": { "groww-pulse-tools": {
       "command": "python", "args": ["-m", "pulse.mcp_server"], "cwd": "/path/to/nextleap-4" } } }
   ```

## How to run

```bash
git clone https://github.com/connectwithtanudewani-lang/nextleap-4 && cd nextleap-4
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                        # Python 3.10+ (MCP SDK)
streamlit run pulse_app.py                             # the Review Pulse app
python -m scripts.run_pulse                            # same workflow in the terminal
python -m pytest -q                                    # 37 tests (24 from M4 + 13 for this milestone)
```

Optional: `GROQ_API_KEY` or `GEMINI_API_KEY` turns on LLM polish of the pulse. `PULSE_WEBHOOK_URL` mirrors both MCP actions to a Zapier/Make catch-hook. `PULSE_OUTPUT_DIR` changes where the doc and drafts are written.

**Deploy:** Streamlit Community Cloud → *New app* → this repo, branch `main`, main file **`pulse_app.py`**. (The Milestone 4 app keeps running from `app.py`.)

## Deliverables map

| Brief asks for | Where |
|---|---|
| Working prototype | https://nextleap-5-groww-review-pulse.streamlit.app/ (`pulse_app.py`) |
| Weekly product pulse | [`outputs/weekly_pulse.md`](outputs/weekly_pulse.md) |
| Notes/Doc snippet with appended entry | [`outputs/notes/product_pulse_notes.md`](outputs/notes/product_pulse_notes.md) |
| Email draft text | [`outputs/email_draft.txt`](outputs/email_draft.txt), [`outputs/drafts/2026-11-29-weekly-pulse.eml`](outputs/drafts/2026-11-29-weekly-pulse.eml) |
| Reviews CSV sample | [`data/reviews_groww_playstore.csv`](data/reviews_groww_playstore.csv) |
| Source list (4–6 URLs) | below, and [`data/pulse_sources.csv`](data/pulse_sources.csv) |
| README: run, MCP approval, fee issue | this file |

## Sources

| # | Source | Used for |
|---|---|---|
| P1 | [Google Play — Groww reviews (India)](https://play.google.com/store/apps/details?id=com.nextbillion.groww&hl=en_IN&gl=IN) | the 111 reviews |
| P2 | [Groww — Brokerage Charges & Pricing](https://groww.in/pricing) | explainer link 1: DP charge amounts, brokerage, GST, statutory charges |
| P3 | [Groww Help — Where can I see the fees I've been charged?](https://groww.in/help/payments-&-withdrawals/payments-charges/where-can-i-see-the-fees-i-ve-been-charged--43) | explainer link 2: where exact charges show up |
| P4 | [Groww Help — What are DP charges?](https://groww.in/help/stocks,-f&o,-ipo-&-mtf/sx-margin/what-are-dp-charges-depository-participant-charges-1) | cross-check: DP split, under-₹100 waiver |
| P5 | [Groww — Brokerage Calculator](https://groww.in/calculators/brokerage-calculator) | cross-check: DP on sell; contract note has exact charges |

Fee facts last checked **29 Nov 2026**.

## Known limits

- **Sample, not census.** Google Play shows reviews by relevance; the CSV mixes the most-relevant feed with 2★ and 5★ slices so praise and mid-ratings are represented. Counts are signals for prioritisation, not market-share numbers.
- **Taxonomy is fixed at 5 themes.** A new kind of complaint lands in the closest theme until someone adds a bucket; the TF-IDF terms per theme are there to spot that.
- **Keyword fee detection** misses confusion phrased without the fee's name ("why did I get less money?") and is English-only.
- **Explainer facts are a snapshot.** If Groww changes pricing, update `FEE_FACTS` and `LAST_CHECKED` in `pulse/fees.py`.
- **Doc and email are files by default** (append-only Markdown + an unsent `.eml`). Writing into Google Docs/Gmail needs the webhook (Zapier/Make) or an MCP host with those connectors. On Streamlit Cloud the files reset when the app restarts — use the download buttons.
- Not affiliated with Groww. Facts only; no investment advice.
