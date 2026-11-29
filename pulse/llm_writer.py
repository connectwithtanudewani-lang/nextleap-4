"""Optional LLM polish for the weekly pulse (Groq or Gemini, same keys as Milestone 4).

The rules-based draft is already complete. If a key is set, the LLM may tighten the
prose, but its output is thrown away unless it:
  - stays <= 250 words and keeps the same section headings,
  - keeps all three user quotes verbatim (no paraphrased "quotes"),
  - introduces no number that isn't already in the draft,
  - adds no links.
Fee facts never pass through the LLM at all.
"""
import os
import re

import requests

from rag.llm import provider

SYSTEM = """You edit an internal weekly product note for a product team.
Rewrite the NOTE to be sharper and easier to scan. Rules:
- Keep the exact markdown headings and section order.
- Keep every line that starts with '>' EXACTLY as it is (these are real user quotes).
- Do not add, change or compute any number, date or rating. Reuse only numbers already in the note.
- No links. No investment advice. Maximum 230 words.
Return only the rewritten note."""

NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
HEADINGS = ("**Top themes**", "**In their words**", "**Key observation**", "**Action ideas**")


def _complete(system, user):
    p = provider()
    if p == "groq":
        r = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
            json={"model": os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"), "temperature": 0.2,
                  "max_tokens": 600, "messages": [{"role": "system", "content": system},
                                                  {"role": "user", "content": user}]},
            timeout=30)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    if p == "gemini":
        model = os.getenv("LLM_MODEL", "gemini-2.0-flash")
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            params={"key": os.environ["GEMINI_API_KEY"]},
            json={"systemInstruction": {"parts": [{"text": system}]},
                  "contents": [{"role": "user", "parts": [{"text": user}]}],
                  "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600}},
            timeout=30)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    return None


def validate(out, draft, quotes):
    from .report import word_count
    if not out or word_count(out) > 250 or "http" in out.lower():
        return False
    if not all(h in out for h in HEADINGS):
        return False
    if not all(q["text"] in out for q in quotes):
        return False
    nums = lambda t: {n.replace(",", "") for n in NUM_RE.findall(t)}
    return nums(out) <= nums(draft)


def rewrite_pulse(draft, quotes):
    """Return (text, mode). text is None when we keep the rules draft."""
    p = provider()
    if not p:
        return None, "rules"
    try:
        out = _complete(SYSTEM, f"NOTE:\n{draft}")
    except Exception:
        return None, "rules (LLM unavailable)"
    out = re.sub(r"^```\w*\n|\n```$", "", out or "").strip()
    if validate(out, draft, quotes):
        return out, p
    return None, "rules (LLM output rejected)"
