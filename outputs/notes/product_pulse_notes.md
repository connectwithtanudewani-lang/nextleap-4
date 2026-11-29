# Groww — Product Pulse Notes

Append-only log. One entry per weekly run.

---

## Entry — 2026-11-29
*Appended 2026-11-29 10:12 UTC via MCP `append_to_notes` (approved)*

**Top themes**
- App stability, bugs & order execution (40 reviews, avg 2.0★)
- Payments, withdrawals & fund transfers (19 reviews, avg 1.8★)
- Customer support & ticket resolution (15 reviews, avg 1.3★)

**Weekly pulse**

### Groww Weekly Product Pulse — week ending 29 Nov 2026
*111 Play Store reviews, 7 Sep 2026 – 25 Nov 2026*

**Top themes**
1. **App stability, bugs & order execution** — 40 reviews, avg 2.0★: lag and freezes in market hours; updates reset charts.
2. **Payments, withdrawals & fund transfers** — 19 reviews, avg 1.8★: withdrawals and US-stock transfers stuck for days.
3. **Customer support & ticket resolution** — 15 reviews, avg 1.3★: scripted replies, tickets open for weeks.

**In their words**
> "Every single time you push an update, all of my technical indicators and chart setups (RSI, MACD, Moving Averages) are completely wiped out!" — 2★, Sep 2026
> "the time taken for conversion and depositing the amount is like forever." — 1★, Nov 2026
> "However what is frustratingly disappointing is the customer service of this company." — 1★, Oct 2026

**Key observation**
67 of 111 reviews are 1–3★ complaints in these three themes. Fee signal: 5 reviews hit the same surprise. The DP charge and other sell deductions appear only in the contract note, so a profitable sell can look like a loss. No review mentions mutual fund exit load.

**Action ideas**
1. Market-hours stability sprint on charts and F&O screens; keep saved chart indicators across app updates.
2. Live tracker with an honest ETA for withdrawals and US-stock transfers; auto-escalate any missed ETA.
3. Show an itemised "you'll receive" breakdown (brokerage, DP charge, STT, GST) before a sell is confirmed.

**Identified fee issue:** DP charge (and other deductions) on selling shares: 5 of 111 reviews say the charge was not shown or not clear before it was deducted.

**Fee explanation**
- A DP (depository participant) charge applies each time shares are sold from a Groww demat account; it is not charged on buy orders, and intraday trades carry ₹0 DP charge.
- For a sale (debit) value of ₹100 or more it is ₹20 per sell transaction: ₹3.50 to the depository + ₹16.50 to Groww (₹19.75 for women investors, whose depository part is ₹3.25).
- For a sale value below ₹100, Groww waives its ₹16.50 part, so only the depository charge applies.
- GST at 18% is added on top of the DP charge (and on brokerage, exchange and SEBI charges).
- It is separate from brokerage (₹20 or 0.1% per executed order, whichever is lower, minimum ₹5) and from statutory charges such as STT, stamp duty, exchange transaction and SEBI turnover charges.
- Exact charges for a trade appear in Stock F&O Balance → All Transactions after the bill posts at end of day, and in the contract note emailed that evening (also under Reports).

**Source links**
- https://groww.in/pricing
- https://groww.in/help/payments-&-withdrawals/payments-charges/where-can-i-see-the-fees-i-ve-been-charged--43
