"""Milestone 5 — Review Pulse (Streamlit).

Run: streamlit run pulse_app.py
Reviews CSV -> themes, quotes, fee confusion -> weekly pulse + fee explainer
-> approval gate -> MCP tools (append to notes doc, create email draft).
"""
import json
import os
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from pulse import actions
from pulse.report import run, word_count

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("PULSE_OUTPUT_DIR", str(ROOT / "outputs"))
OUT = Path(os.environ["PULSE_OUTPUT_DIR"])

st.set_page_config(page_title="Review Pulse", page_icon="📈", layout="centered")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stApp *:not([data-testid="stIconMaterial"]) { font-family:'Plus Jakarta Sans', system-ui, sans-serif !important; }
.stApp { background:#F7F6FF; color:#17142B; }
header[data-testid="stHeader"] { background:transparent; }
[data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"] { display:none !important; }
.block-container { max-width:860px; padding-top:1rem; padding-bottom:5rem; }
.rp-brand { display:flex; align-items:center; gap:10px; min-height:44px; }
.rp-logo { width:34px; height:34px; border-radius:10px; background:#5B3FD6; color:#fff; font-weight:800; font-size:13px;
           display:flex; align-items:center; justify-content:center; }
.rp-name { font-weight:700; font-size:17px; }
.rp-pill { font-size:12px; font-weight:600; color:#2B4FB8; background:#E3EBFF; padding:4px 10px; border-radius:999px; }
.rp-hero h1 { font-size:34px !important; line-height:1.15 !important; font-weight:800 !important; letter-spacing:-.02em;
              margin:22px 0 8px !important; padding:0 !important; color:#17142B !important; }
.rp-hero p { color:#575272; font-size:15px; margin:0 0 6px; }
.rp-step { display:flex; align-items:baseline; gap:12px; margin:38px 0 4px; }
.rp-num { font-size:13px; font-weight:800; color:#5B3FD6; background:#ECE7FF; border-radius:8px; padding:3px 8px; }
.rp-step h2 { font-size:22px !important; font-weight:800 !important; margin:0 !important; padding:0 !important; color:#17142B !important; }
.rp-sub { color:#615C7C; font-size:14px; margin:0 0 14px; }
.rp-card { background:#fff; border:1px solid #E4E0F7; border-radius:18px; padding:18px 20px; margin-bottom:12px; }
.rp-kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:14px; }
.rp-kpi { background:#fff; border:1px solid #E4E0F7; border-radius:16px; padding:12px 14px; }
.rp-kpi b { display:block; font-size:22px; font-weight:800; color:#17142B; }
.rp-kpi span { font-size:12px; color:#615C7C; }
.rp-theme { display:grid; grid-template-columns: 1fr 120px; gap:6px 16px; align-items:center; padding:12px 0; border-top:1px solid #EFECFA; }
.rp-theme:first-child { border-top:none; }
.rp-tl { font-weight:700; font-size:15px; }
.rp-top { font-size:11px; font-weight:800; color:#fff; background:#5B3FD6; border-radius:6px; padding:2px 6px; margin-left:6px; letter-spacing:.04em; }
.rp-bar { height:8px; background:#EFECFA; border-radius:99px; overflow:hidden; grid-column:1 / -1; }
.rp-bar i { display:block; height:100%; background:linear-gradient(90deg,#7C5CFF,#5B3FD6); border-radius:99px; }
.rp-meta { font-size:13px; color:#615C7C; text-align:right; }
.rp-terms { grid-column:1 / -1; font-size:12px; color:#8A85A3; }
.rp-quote { border-left:3px solid #7C5CFF; padding:4px 0 4px 14px; margin:10px 0 14px; font-size:15px; line-height:1.55; }
.rp-quote small { display:block; color:#615C7C; font-size:12px; margin-top:4px; }
.rp-fee { display:grid; grid-template-columns: 1fr 90px 90px; gap:4px 10px; font-size:14px; }
.rp-fee .h { font-size:12px; color:#615C7C; font-weight:700; text-transform:uppercase; letter-spacing:.05em; }
.rp-fee .hit { font-weight:800; color:#4A32C4; }
.rp-flag { background:#FFF4D6; border:1px solid #F3D88E; border-radius:14px; padding:12px 14px; font-size:14px; margin-top:12px; }
.rp-tool { display:flex; gap:10px; align-items:center; font-weight:700; font-size:15px; }
.rp-tool code { background:#ECE7FF; color:#4A32C4; border-radius:6px; padding:2px 7px; font-size:13px; }
.rp-ok { background:#E8F7EE; border:1px solid #B5E3C6; border-radius:14px; padding:12px 14px; font-size:14px; margin:8px 0; }
.rp-no { background:#FDECEC; border:1px solid #F3C0C0; border-radius:14px; padding:12px 14px; font-size:14px; margin:8px 0; }
.stButton > button[kind="primary"] { background:#5B3FD6; border-color:#5B3FD6; border-radius:999px; font-weight:700; }
.stButton > button[kind="secondary"] { border-radius:999px; }
@media (max-width:640px){ .rp-kpis{grid-template-columns:repeat(2,1fr);} .rp-hero h1{font-size:26px !important;} .rp-pill{display:none;} }
</style>
""", unsafe_allow_html=True)


def step(n, title, sub):
    st.markdown(f'<div class="rp-step"><span class="rp-num">{n}</span><h2>{title}</h2></div>'
                f'<p class="rp-sub">{sub}</p>', unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def get_run(csv_bytes, weeks, run_date):
    import io
    src = io.BytesIO(csv_bytes) if csv_bytes else None
    return run(src, run_date, weeks)


# ---------- top bar + controls ----------
st.markdown('<div class="rp-brand"><div class="rp-logo">rp</div><div class="rp-name">Review Pulse</div>'
            '<div class="rp-pill">Groww · Google Play</div></div>', unsafe_allow_html=True)
st.markdown('<div class="rp-hero"><h1>What are Groww users<br>telling us this week?</h1>'
            '<p>Public reviews in, a product pulse and a support-ready fee explainer out. '
            'Nothing is logged or emailed until you approve it.</p></div>', unsafe_allow_html=True)

with st.expander("Data & settings"):
    c1, c2 = st.columns([1, 2])
    weeks = c1.select_slider("Window (weeks)", options=[8, 10, 12], value=12)
    up = c2.file_uploader("Use another reviews CSV (review_id, date, rating, text[, helpful_count])", type="csv")
    st.caption("Default: 111 public Groww reviews from Google Play (India), 7 Sep – 25 Nov 2026. "
               "Reviewer names were dropped at collection.")

try:
    r = get_run(up.getvalue() if up else None, weeks, date.today())
except ValueError as e:
    st.error(f"Couldn't read that CSV: {e}")
    st.stop()

# ---------- 01 review intelligence ----------
step("01", "Review intelligence", f"{r.n_reviews} reviews from {r.window[0]:%-d %b} to {r.window[1]:%-d %b %Y}, "
     f"clustered into {len(r.all_themes)} themes. Ranked by how many 1–3★ reviews each theme holds.")
crit_all = sum(t.critical for t in r.all_themes)
fee_n = r.fee.confused if r.fee else 0
st.markdown(f"""<div class="rp-kpis">
<div class="rp-kpi"><b>{r.n_reviews}</b><span>reviews analysed</span></div>
<div class="rp-kpi"><b>{round(100 * crit_all / r.n_reviews)}%</b><span>rated 1–3★</span></div>
<div class="rp-kpi"><b>{len(r.all_themes)}</b><span>themes (max 5)</span></div>
<div class="rp-kpi"><b>{fee_n}</b><span>confused about one fee</span></div></div>""", unsafe_allow_html=True)

mx = max(t.count for t in r.all_themes)
rows = []
for i, t in enumerate(r.all_themes):
    badge = '<span class="rp-top">TOP 3</span>' if i < 3 else ""
    rows.append(f'<div class="rp-theme"><div class="rp-tl">{escape(t.label)}{badge}</div>'
                f'<div class="rp-meta">{t.count} reviews · {t.avg_rating}★</div>'
                f'<div class="rp-bar"><i style="width:{100 * t.count / mx:.0f}%"></i></div>'
                f'<div class="rp-terms">{t.critical} critical · terms: {escape(", ".join(t.top_terms[:5]))}</div></div>')
st.markdown(f'<div class="rp-card">{"".join(rows)}</div>', unsafe_allow_html=True)

qs = "".join(f'<div class="rp-quote">“{escape(q["text"])}”<small>{q["rating"]}★ · {escape(q["theme"])} · '
             f'{q["date"]}</small></div>' for q in r.quotes)
st.markdown(f'<div class="rp-card"><b>Three real user quotes</b>{qs}</div>', unsafe_allow_html=True)

fee_rows = ['<div class="h">Fee / charge</div><div class="h">Mentions</div><div class="h">Confused</div>']
for s in r.fee_ranking:
    cls = ' class="hit"' if r.fee and s.key == r.fee.key else ""
    fee_rows.append(f"<div{cls}>{escape(s.label)}</div><div{cls}>{s.mentions}</div><div{cls}>{s.confused}</div>")
flag = (f'<div class="rp-flag"><b>Recurring confusion:</b> {escape(r.fee_issue_line())}</div>' if r.fee
        else '<div class="rp-flag">No recurring fee confusion in this window.</div>')
st.markdown(f'<div class="rp-card"><b>Fee & charge signals</b><p class="rp-sub" style="margin:4px 0 10px">'
            f'“Confused” = the review names the fee and says it was hidden, unclear or unexpected.</p>'
            f'<div class="rp-fee">{"".join(fee_rows)}</div>{flag}</div>', unsafe_allow_html=True)

# ---------- 02 weekly pulse ----------
step("02", "Weekly product pulse", f"Internal note · {word_count(r.weekly_pulse)} words (limit 250) · "
     f"written by: {r.pulse_mode}")
with st.container(border=True):
    st.markdown(r.weekly_pulse)
st.download_button("Download pulse (.md)", r.weekly_pulse, "weekly_pulse.md", icon=":material/download:")

# ---------- 03 fee explainer ----------
step("03", "Fee explainer", "Support snippet for the confusion found in step 01. Facts copied from Groww's "
     "official pricing and help pages, not generated.")
if r.explainer_md:
    with st.container(border=True):
        st.markdown(r.explainer_md)
    st.download_button("Download explainer (.md)", r.explainer_md, "fee_explainer.md", icon=":material/download:")
else:
    st.info("No verified explainer for this fee yet — add its facts to pulse/fees.py.")

# ---------- 04 MCP actions ----------
step("04", "Share to internal tools (MCP)", "Two tool calls are queued on the MCP server. "
     "They only run if you approve them here.")
to = st.text_input("Draft email recipient", value="product-team@example.com")
calls = actions.plan(r, to)
sig = json.dumps([c.arguments for c in calls], sort_keys=True, default=str)
if st.session_state.get("plan_sig") != sig:
    st.session_state.plan_sig = sig
    st.session_state.decision = None
    st.session_state.results = None

for c in calls:
    with st.container(border=True):
        st.markdown(f'<div class="rp-tool">⏸ <code>{c.tool}</code> {escape(c.why)}</div>', unsafe_allow_html=True)
        if c.tool == "create_email_draft":
            st.markdown(f"**To:** {escape(c.arguments['to'])}  \n**Subject:** {escape(c.arguments['subject'])}")
            with st.expander("Email body"):
                st.text(c.arguments["body"])
        else:
            with st.expander("Entry that will be appended (JSON)"):
                st.json(c.arguments)

if st.session_state.decision is None:
    reviewed = st.checkbox("I've reviewed both actions")
    b1, b2 = st.columns(2)
    if b1.button("Approve & run", type="primary", disabled=not reviewed, use_container_width=True,
                 icon=":material/check:"):
        with st.spinner("Calling MCP tools…"):
            st.session_state.results = actions.execute(calls, approved=True)
        st.session_state.decision = "approved"
        st.rerun()
    if b2.button("Reject", use_container_width=True, icon=":material/close:"):
        actions.execute(calls, approved=False)
        st.session_state.decision = "rejected"
        st.rerun()
elif st.session_state.decision == "rejected":
    st.markdown('<div class="rp-no">Rejected. No tool was called; the decision is logged.</div>',
                unsafe_allow_html=True)
    if st.button("Review again"):
        st.session_state.decision = None
        st.rerun()
else:
    for res in st.session_state.results or []:
        p = res.get("result", {})
        if res.get("is_error") or "error" in res:
            st.markdown(f'<div class="rp-no"><b>{res["tool"]}</b> failed: {escape(str(p or res))}</div>',
                        unsafe_allow_html=True)
        elif res["tool"] == "append_to_notes":
            st.markdown(f'<div class="rp-ok">✓ <b>append_to_notes</b> — added “{escape(p.get("entry_heading", ""))}” '
                        f'to the product notes doc. Webhook: {escape(p.get("webhook", "-"))}.</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="rp-ok">✓ <b>create_email_draft</b> — draft saved, <b>not sent</b>. '
                        f'Webhook: {escape(p.get("webhook", "-"))}.</div>', unsafe_allow_html=True)
    notes = OUT / "notes" / "product_pulse_notes.md"
    drafts = sorted((OUT / "drafts").glob("*.eml"))
    d1, d2 = st.columns(2)
    if notes.exists():
        txt = notes.read_text(encoding="utf-8")
        d1.download_button("Notes doc (.md)", txt, "product_pulse_notes.md", icon=":material/description:",
                           use_container_width=True)
        with st.expander("Latest notes entry"):
            st.markdown(txt.split("\n---\n")[-1])
    if drafts:
        d2.download_button("Email draft (.eml)", drafts[-1].read_bytes(), drafts[-1].name,
                           icon=":material/mail:", use_container_width=True)
    if st.button("Start over"):
        st.session_state.decision = None
        st.rerun()

st.caption("Facts-only; no investment advice. Reviews are public Google Play reviews; reviewer names are not stored. "
           "Not affiliated with Groww.")
