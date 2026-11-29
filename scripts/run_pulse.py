"""CLI: python -m scripts.run_pulse [--csv PATH] [--date YYYY-MM-DD] [--yes] [--no-llm]

Prints Step 1–3 outputs, writes them to outputs/, shows the planned MCP calls,
then asks for approval before calling any tool. --yes skips the prompt (CI only).
"""
import argparse
from datetime import date
from pathlib import Path

from pulse import actions
from pulse.report import run, word_count

OUT = Path(__file__).resolve().parent.parent / "outputs"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--date", help="run date (default today)")
    ap.add_argument("--weeks", type=int, default=12)
    ap.add_argument("--to", default="product-team@example.com")
    ap.add_argument("--yes", action="store_true", help="approve without prompting")
    ap.add_argument("--no-llm", action="store_true")
    a = ap.parse_args()

    r = run(a.csv, date.fromisoformat(a.date) if a.date else None, a.weeks, use_llm=not a.no_llm)

    print(f"\n== STEP 1 · Review intelligence ({r.n_reviews} reviews, {r.window[0]} → {r.window[1]})")
    for t in r.all_themes:
        print(f"  {t.label:42s} {t.count:3d} reviews  {t.critical:3d} critical  avg {t.avg_rating}★")
    print("  Fee signals (confused / mentions):",
          ", ".join(f"{s.key} {s.confused}/{s.mentions}" for s in r.fee_ranking))
    print(f"  → {r.fee_issue_line()}")

    OUT.mkdir(exist_ok=True)
    (OUT / "weekly_pulse.md").write_text(r.weekly_pulse + "\n", encoding="utf-8")
    (OUT / "fee_explainer.md").write_text(r.explainer_md + "\n", encoding="utf-8")
    subject, body = r.email()
    (OUT / "email_draft.txt").write_text(f"Subject: {subject}\n\n{body}\n", encoding="utf-8")

    print(f"\n== STEP 2 · Weekly pulse ({word_count(r.weekly_pulse)} words, mode: {r.pulse_mode})\n")
    print(r.weekly_pulse)
    print("\n== STEP 3 · Fee explainer\n")
    print(r.explainer_md)

    calls = actions.plan(r, a.to)
    print("\n== MCP · planned tool calls (nothing has run yet)\n")
    for c in calls:
        print(f"  • {c.tool}: {c.why}")
    if a.yes:
        ok = True
    else:
        ok = input("\nApprove these 2 MCP actions? [y/N] ").strip().lower() in ("y", "yes")
    results = actions.execute(calls, ok)
    if not ok:
        print("Rejected. No tool was called (decision logged to outputs/approvals.jsonl).")
        return
    for res in results:
        print(f"  ✓ {res['tool']}: {res['result']}")


if __name__ == "__main__":
    main()
