"""Milestone 5 checks: brief constraints are enforced by code, not by hope."""
import csv
import io
import re
from datetime import date
from email import policy
from email.parser import BytesParser

import pytest

from pulse import actions, fees, themes
from pulse.reviews import DEFAULT_CSV, load_reviews
from pulse.report import run, word_count

RUN_DATE = date(2026, 11, 29)


@pytest.fixture(scope="module")
def r():
    return run(run_date=RUN_DATE)


@pytest.fixture(scope="module")
def raw_texts():
    return [row["text"] for row in csv.DictReader(open(DEFAULT_CSV, encoding="utf-8"))]


def test_window_is_8_to_12_weeks(r):
    span = (r.window[1] - r.window[0]).days
    assert 7 * 8 - 7 <= span <= 7 * 12 and r.n_reviews >= 100


def test_at_most_five_themes_and_three_top(r):
    assert 1 <= len(r.all_themes) <= 5
    assert len(r.top_themes) == 3
    assert sum(t.count for t in r.all_themes) == r.n_reviews  # every review lands in exactly one theme


def test_three_quotes_are_verbatim_and_distinct(r, raw_texts):
    assert len(r.quotes) == 3
    assert len({q["review_id"] for q in r.quotes}) == 3
    for q in r.quotes:
        assert any(q["text"] in t for t in raw_texts), q["text"]


def test_fee_issue_comes_from_reviews(r):
    assert r.fee is not None and r.fee.key == "dp_charges"
    assert r.fee.confused >= 3
    by_id = {x.review_id: x.text.lower() for x in load_reviews()}
    for rid in r.fee.review_ids:
        assert re.search(r"dp charge|contract note|sell|sold", by_id[rid])
    exit_load = next(s for s in r.fee_ranking if s.key == "exit_load")
    assert exit_load.mentions == 0  # we did not force the brief's example


def test_pulse_structure_and_length(r):
    assert word_count(r.weekly_pulse) <= 250
    for h in ("**Top themes**", "**In their words**", "**Key observation**", "**Action ideas**"):
        assert h in r.weekly_pulse
    actions_block = r.weekly_pulse.split("**Action ideas**")[1]
    assert len(re.findall(r"^\d\. ", actions_block, re.M)) == 3


def test_explainer_rules(r):
    assert 1 <= len(r.explainer_bullets) <= 6
    assert len(r.source_links) == 2
    assert all(u.startswith("https://groww.in/") for u in r.source_links)
    assert "Last checked:" in r.explainer_md
    assert not re.search(r"\b(should|recommend|best|better)\b", r.explainer_md, re.I)


def test_notes_payload_has_exact_keys(r):
    assert set(r.notes_payload()) == {"date", "top_themes", "weekly_pulse", "identified_fee_issue",
                                      "explanation_bullets", "source_links"}


def test_email_subject_and_body(r):
    subject, body = r.email()
    assert subject.startswith("Weekly Product Pulse + Customer Clarification —")
    assert "WEEKLY PRODUCT PULSE" in body and "SUPPORT SNIPPET" in body


def test_pii_is_scrubbed():
    csv_text = ("review_id,date,rating,text\n"
                "x1,2026-11-20,1,\"call me 9876543210 or mail a.b@gmail.com, PAN ABCDE1234F\"\n")
    (rev,) = load_reviews(io.StringIO(csv_text))
    assert "9876543210" not in rev.text and "gmail" not in rev.text and "ABCDE1234F" not in rev.text


def test_bad_csv_is_rejected():
    with pytest.raises(ValueError):
        load_reviews(io.StringIO("id,stars\n1,5\n"))


def test_rejection_runs_no_tool(r, tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_OUTPUT_DIR", str(tmp_path))
    assert actions.execute(actions.plan(r), approved=False) == []
    assert not (tmp_path / "notes").exists() and not (tmp_path / "drafts").exists()
    assert '"decision": "rejected"' in (tmp_path / "approvals.jsonl").read_text()


def test_approval_calls_mcp_tools(r, tmp_path, monkeypatch):
    monkeypatch.setenv("PULSE_OUTPUT_DIR", str(tmp_path))
    monkeypatch.delenv("PULSE_WEBHOOK_URL", raising=False)
    res = actions.execute(actions.plan(r, "pm@example.com"), approved=True)
    assert [x["tool"] for x in res] == ["append_to_notes", "create_email_draft"]
    assert all(not x["is_error"] for x in res)
    notes = (tmp_path / "notes" / "product_pulse_notes.md").read_text()
    assert "Entry — 2026-11-29" in notes and r.source_links[0] in notes
    (eml,) = (tmp_path / "drafts").glob("*.eml")
    msg = BytesParser(policy=policy.default).parse(open(eml, "rb"))
    assert msg["X-Unsent"] == "1" and msg["To"] == "pm@example.com"
    assert res[1]["result"]["sent"] is False


def test_theme_scoring_is_explainable():
    assert themes.score("withdrawal not credited for 3 days")["payments"] > 0
    assert fees.detect([type("R", (), {"review_id": "z", "text": "DP charges not shown when selling"})()])[0].key \
        == "dp_charges"
