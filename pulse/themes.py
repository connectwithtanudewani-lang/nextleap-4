"""Step 1 — cluster reviews into at most 5 themes, rank them, pull real quotes.

Clustering is a fixed 5-theme taxonomy with weighted keyword scoring. It's
deliberately boring: every assignment can be explained ("matched 'withdraw',
'credited'"), the same CSV always gives the same pulse, and it needs no API key.
TF-IDF terms per theme are reported alongside so you can see what each cluster
is actually made of, and spot when the taxonomy needs a new bucket.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from sklearn.feature_extraction.text import TfidfVectorizer

# key -> (label, {pattern: weight}). Weight 3 = unambiguous phrase, 1 = weak hint.
THEMES = {
    "payments": ("Payments, withdrawals & fund transfers", {
        r"withdr[ae]w\w*": 3, r"redeem\w*|redemption": 3, r"refund\w*": 3, r"\bcredited\b": 2,
        r"add(ed)? money|adding money|add funds": 3, r"transfer\w*": 2, r"autopay|mandate|\bsips?\b (gets )?cancel\w*": 3,
        r"\bupi\b": 2, r"us stocks?|usd|dollars?|conversion": 2, r"blocked (amount|funds)": 3,
        r"bank account|bank statement|partner bank": 1, r"wallet": 1, r"payment method": 2,
        r"deposit\w*": 2, r"payout|instant withdrawal": 3,
    }),
    "support": ("Customer support & ticket resolution", {
        r"customer (care|support|service)": 2, r"support (team|service|executive)": 2,
        r"help ?cent(er|re)": 2, r"\btickets?\b|token number": 2, r"unresolved|not resolved|no resolution": 3,
        r"follow[- ]?ups?": 2, r"no response|not responding|unresponsive": 2,
        r"calls? (are )?not (being )?answered|disconnect\w*": 2, r"\bsupport\b": 1,
    }),
    "reliability": ("App stability, bugs & order execution", {
        r"\blag\w*": 3, r"freez\w*|hang\w*|stuck": 3, r"crash\w*": 3, r"glitch\w*|bugs?\b": 3,
        r"not working|doesn'?t work|stops? working": 2, r"\bslow\b|too long to load|loading": 2,
        r"\bupdate[sd]?\b": 1, r"404|error": 2, r"chart\w*": 1, r"slippage|executed (at|near)": 3,
        r"stop-?loss|target": 1, r"refresh\w*|delayed": 1, r"wrong information|incorrect\w*": 2,
        r"server": 2, r"misclick|miss click": 2,
    }),
    "charges": ("Charges & fee transparency", {
        r"\bdp charges?\b": 4, r"contract note": 3, r"brokerage|brockarage": 3,
        r"\bcharges?\b|charged": 2, r"\bfees?\b": 2, r"\bstt\b|stamp duty|duties|taxes": 3,
        r"deduct\w*": 2, r"hidden": 2, r"per-order": 2,
    }),
    "features": ("Feature requests & UX polish", {
        r"feature": 2, r"please (add|include|introduce|provide|consider)|kindly add": 3,
        r"would (be|like)|i request|request (for|an)": 2, r"suggest\w*": 2,
        r"\bui\b|interface|user[- ]friendly|easy to (use|navigate)": 2, r"font": 2,
        r"option to|add an option": 2, r"indicator\w*|fibonacci|alert\w*|calend[ae]r": 1,
        r"home button|widget|paper trading": 2,
    }),
}
# Tie-break order: a specific product problem beats "support" (most angry reviews
# mention support on the way to describing the real issue).
THEME_ORDER = ["charges", "payments", "reliability", "support", "features"]
_COMPILED = {k: [(re.compile(p, re.I), w) for p, w in pats.items()] for k, (_, pats) in THEMES.items()}


@dataclass
class Theme:
    key: str
    label: str
    reviews: list = field(default_factory=list)
    top_terms: list = field(default_factory=list)

    @property
    def count(self):
        return len(self.reviews)

    @property
    def critical(self):
        return sum(1 for r in self.reviews if r.rating <= 3)

    @property
    def avg_rating(self):
        return round(sum(r.rating for r in self.reviews) / self.count, 1) if self.reviews else 0.0


def score(text):
    """Return {theme: weighted hits} for one review."""
    out = {}
    for key, pats in _COMPILED.items():
        s = sum(w * len(p.findall(text)) for p, w in pats)
        if s:
            out[key] = s
    return out


def assign(review):
    """Primary theme = highest score; ties go to the earlier (more actionable) theme."""
    s = score(review.text)
    if not s:
        return "features" if review.rating >= 4 else "reliability"
    return max(THEME_ORDER, key=lambda k: (s.get(k, 0), -THEME_ORDER.index(k)))


def cluster(reviews):
    """Assign every review to one of <=5 themes; return themes sorted by size."""
    buckets = defaultdict(list)
    for r in reviews:
        buckets[assign(r)].append(r)
    themes = [Theme(k, THEMES[k][0], buckets[k]) for k in THEME_ORDER if buckets[k]]
    _attach_terms(themes)
    # Rank by critical volume (reviews rated 1-3), then total volume. A theme of
    # 5-star feature wishes shouldn't outrank one full of people losing money.
    themes.sort(key=lambda t: (-t.critical, -t.count, t.avg_rating))
    return themes


def _attach_terms(themes, n=6):
    docs = [" ".join(r.text for r in t.reviews) for t in themes]
    if len(docs) < 2:
        return
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1,
                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z&]+\b", sublinear_tf=True)
    m = vec.fit_transform(docs)
    vocab = vec.get_feature_names_out()
    for i, t in enumerate(themes):
        row = m[i].toarray().ravel()
        t.top_terms = [vocab[j] for j in row.argsort()[::-1][:n]]


_SENT = re.compile(r"(?<=[.!?])\s+")


def best_quote(theme, max_words=24, exclude=()):
    """A real, verbatim sentence from the most-upvoted critical review in the theme."""
    pats = _COMPILED[theme.key]
    pool = [r for r in theme.reviews if r.rating <= 3 and r.review_id not in exclude] or \
           [r for r in theme.reviews if r.review_id not in exclude]
    for r in sorted(pool, key=lambda r: (-r.helpful, r.rating)):
        sents = [s.strip() for s in _SENT.split(r.text) if s.strip()]
        ranked = sorted(sents, key=lambda s: -sum(w * len(p.findall(s)) for p, w in pats))
        for s in ranked:
            words = s.split()
            if 6 <= len(words) <= max_words and sum(len(p.findall(s)) for p, _ in pats):
                return {"text": s, "review_id": r.review_id, "rating": r.rating,
                        "date": r.date.isoformat(), "helpful": r.helpful, "theme": theme.label}
    return None


def quotes_for(themes, k=3):
    """One quote per top theme (k of them), never two from the same review."""
    out, used = [], set()
    for t in themes[:k]:
        q = best_quote(t, exclude=used)
        if q:
            out.append(q)
            used.add(q["review_id"])
    return out


def weekly_counts(reviews, key=None):
    """ISO-week -> number of reviews (optionally only those whose primary theme is `key`)."""
    c = Counter()
    for r in reviews:
        if key is None or assign(r) == key:
            y, w, _ = r.date.isocalendar()
            c[f"{y}-W{w:02d}"] += 1
    return dict(sorted(c.items()))
