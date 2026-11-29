"""Load the public reviews CSV and keep only the analysis window (default: last 12 weeks)."""
import csv
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DEFAULT_CSV = DATA / "reviews_groww_playstore.csv"
REQUIRED = ("review_id", "date", "rating", "text")

# Reviews are public, but we still never surface contact details from them.
PII_PATTERNS = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),                 # email
    re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)"),  # Indian mobile
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),                  # PAN
    re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"),               # Aadhaar-like
]


@dataclass
class Review:
    review_id: str
    date: date
    rating: int
    text: str
    helpful: int = 0


def scrub(text):
    for p in PII_PATTERNS:
        text = p.sub("[redacted]", text)
    return text


def load_reviews(source=DEFAULT_CSV, weeks=12, today=None):
    """Read a CSV (path or file-like) and return reviews inside the window, newest first."""
    if hasattr(source, "read"):
        raw = source.read()
        lines = (raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw).splitlines()
    else:
        lines = Path(source).read_text(encoding="utf-8-sig").splitlines()
    reader = csv.DictReader(lines)
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"CSV is missing column(s): {', '.join(missing)}")

    rows = []
    for r in reader:
        text = (r.get("text") or "").strip()
        if not text:
            continue
        rows.append(Review(
            review_id=r["review_id"].strip(),
            date=date.fromisoformat(r["date"].strip()[:10]),
            rating=int(float(r["rating"])),
            text=scrub(text),
            helpful=int(float(r.get("helpful_count") or 0)),
        ))
    if not rows:
        raise ValueError("No reviews with text found in the CSV.")

    end = today or max(r.date for r in rows)
    start = end - timedelta(weeks=weeks)
    kept = [r for r in rows if start < r.date <= end]
    kept.sort(key=lambda r: r.date, reverse=True)
    return kept
