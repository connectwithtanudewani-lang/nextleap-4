"""Step 1b — find the fee/charge users are most confused about, and hold its verified facts.

Detection is two-part on purpose: a review counts toward a fee only if it names
the fee (or its tell-tale context) AND shows a confusion cue ("not shown",
"hidden", "didn't know", "deducted without reason"...). "Brokerage is too high"
is a pricing complaint, not confusion, so it doesn't count.

The explainer facts are NOT generated. They were read off Groww's official
pricing and help pages (see FEE_FACTS[...]["sources"], checked on LAST_CHECKED)
and are stored here verbatim-in-meaning, the same way Milestone 4 stores its
hand-verified chunks. The LLM never writes a fee number.
"""
import re
from dataclasses import dataclass, field

LAST_CHECKED = "2026-11-29"

FEE_TYPES = {
    "dp_charges": {
        "label": "DP charge (and other deductions) on selling shares",
        "patterns": [r"\bdp charges?\b", r"contract note", r"depository",
                     r"\bsell\w*\b[^.]{0,120}\b(charges?|deduct\w*|brokerage|fees?)",
                     r"\b(charges?|deduct\w*|deductions)\b[^.]{0,120}\bsell\w*",
                     r"bought[^.]{0,80}sold[^.]{0,120}(received|credited)"],
    },
    "statutory": {
        "label": "STT, stamp duty & other statutory charges",
        "patterns": [r"\bstt\b", r"stamp duty", r"duties", r"charges by government", r"\btaxes\b"],
    },
    "brokerage": {
        "label": "Brokerage",
        "patterns": [r"brokerage|brockarage"],
    },
    "exit_load": {
        "label": "Mutual fund exit load",
        "patterns": [r"exit load"],
    },
    "expense_ratio": {
        "label": "Mutual fund expense ratio",
        "patterns": [r"expense ratio|\bter\b"],
    },
    "mtf_interest": {
        "label": "MTF / margin interest",
        "patterns": [r"\bmtf\b|margin interest|interest charges?"],
    },
}

CONFUSION_CUES = re.compile(
    r"not (clearly )?(shown|showing|displayed|visible|explained|clear)|neglects to show|"
    r"hidden|confus\w*|surpris\w*|didn'?t know|don'?t know|without (any )?reason|"
    r"can(not|'t) explain|small text|check contract note|deluding|not clear|"
    r"lower than|less than the amount|only around|deduct\w*|unexpected\w*|"
    r"should be able to see|before confirming|no answer", re.I)

_FEE_RE = {k: [re.compile(p, re.I) for p in v["patterns"]] for k, v in FEE_TYPES.items()}


@dataclass
class FeeSignal:
    key: str
    label: str
    mentions: int = 0
    confused: int = 0
    review_ids: list = field(default_factory=list)


def detect(reviews):
    """Return fee signals sorted by confused-review count (then mentions)."""
    sig = {k: FeeSignal(k, v["label"]) for k, v in FEE_TYPES.items()}
    for r in reviews:
        cue = bool(CONFUSION_CUES.search(r.text))
        for k, pats in _FEE_RE.items():
            if any(p.search(r.text) for p in pats):
                sig[k].mentions += 1
                if cue:
                    sig[k].confused += 1
                    sig[k].review_ids.append(r.review_id)
    return sorted(sig.values(), key=lambda s: (-s.confused, -s.mentions))


def top_issue(reviews):
    ranked = detect(reviews)
    top = ranked[0]
    if top.confused == 0:
        return None, ranked
    return top, ranked


# ---- Verified facts for the explainer (one entry per fee we can explain) ----
SOURCES = {
    "pricing": ("Groww — Brokerage Charges & Pricing", "https://groww.in/pricing"),
    "dp_help": ("Groww Help — What are DP charges (depository participant charges)?",
                "https://groww.in/help/stocks,-f&o,-ipo-&-mtf/sx-margin/what-are-dp-charges-depository-participant-charges-1"),
    "fees_help": ("Groww Help — Where can I see the fees I've been charged?",
                  "https://groww.in/help/payments-&-withdrawals/payments-charges/where-can-i-see-the-fees-i-ve-been-charged--43"),
    "calculator": ("Groww — Brokerage Calculator", "https://groww.in/calculators/brokerage-calculator"),
}

FEE_FACTS = {
    "dp_charges": {
        "title": "DP charge on selling shares (Groww)",
        "bullets": [
            "A DP (depository participant) charge applies each time shares are sold from a Groww "
            "demat account; it is not charged on buy orders, and intraday trades carry ₹0 DP charge.",
            "For a sale (debit) value of ₹100 or more it is ₹20 per sell transaction: ₹3.50 to the "
            "depository + ₹16.50 to Groww (₹19.75 for women investors, whose depository part is ₹3.25).",
            "For a sale value below ₹100, Groww waives its ₹16.50 part, so only the depository charge applies.",
            "GST at 18% is added on top of the DP charge (and on brokerage, exchange and SEBI charges).",
            "It is separate from brokerage (₹20 or 0.1% per executed order, whichever is lower, minimum ₹5) "
            "and from statutory charges such as STT, stamp duty, exchange transaction and SEBI turnover charges.",
            "Exact charges for a trade appear in Stock F&O Balance → All Transactions after the bill posts at "
            "end of day, and in the contract note emailed that evening (also under Reports).",
        ],
        # The two links shown with the explainer. Bullets 1–5 are on the pricing page,
        # bullet 6 is on the fees help page; the DP help page backs bullets 2–3 too.
        "links": ["pricing", "fees_help"],
        "also_verified_on": ["dp_help", "calculator"],
    },
}
