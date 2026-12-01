// STEP 1 — Review intelligence (n8n Code node, "Run Once for All Items").
// Input: one item whose json.data is the raw reviews CSV text (from "Fetch reviews CSV").
// Output: one item with themes, top 3, 3 verbatim quotes, fee signals and the top fee issue.
// Same taxonomy, weights and rules as pulse/themes.py + pulse/fees.py in the repo.
const T = /*TABLES*/ null;
const cfg = $('Config').first().json;
const WEEKS = Number(cfg.weeks || 12);

// ---------- CSV ----------
function parseCSV(text) {
  const rows = []; let row = []; let f = ''; let q = false;
  text = text.replace(/^﻿/, '');
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"' && text[i + 1] === '"') { f += '"'; i++; }
      else if (c === '"') q = false;
      else f += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(f); rows.push(row); row = []; f = '';
    } else f += c;
  }
  if (f.length || row.length) { row.push(f); rows.push(row); }
  const head = rows.shift().map(h => h.trim());
  return rows.filter(r => r.length > 1).map(r => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ''])));
}

const PII = [/[\w.+-]+@[\w-]+\.[\w.]+/g, /(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)/g,
             /\b[A-Z]{5}\d{4}[A-Z]\b/g, /\b\d{4}\s?\d{4}\s?\d{4}\b/g];
const scrub = t => PII.reduce((s, p) => s.replace(p, '[redacted]'), t);

const raw = $input.first().json.data;
if (typeof raw !== 'string' || !raw.includes('review_id')) {
  throw new Error('Expected the reviews CSV text in json.data (columns: review_id, date, rating, text).');
}
let reviews = parseCSV(raw)
  .filter(r => (r.text || '').trim())
  .map(r => ({ review_id: r.review_id.trim(), date: r.date.trim().slice(0, 10), rating: parseInt(r.rating, 10),
               text: scrub(r.text.trim()), helpful: parseInt(r.helpful_count || '0', 10) || 0 }));
const end = reviews.reduce((m, r) => (r.date > m ? r.date : m), '0000');
const startD = new Date(end + 'T00:00:00Z'); startD.setUTCDate(startD.getUTCDate() - 7 * WEEKS);
const start = startD.toISOString().slice(0, 10);
reviews = reviews.filter(r => r.date > start && r.date <= end)
                 .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
const n = reviews.length;

// ---------- themes ----------
const RX = {};
for (const [k, v] of Object.entries(T.THEMES)) RX[k] = v.patterns.map(([p, w]) => [new RegExp(p, 'gi'), w]);
const hits = (re, s) => (s.match(re) || []).length;
const score = text => {
  const out = {};
  for (const [k, pats] of Object.entries(RX)) {
    const s = pats.reduce((a, [re, w]) => a + w * hits(re, text), 0);
    if (s) out[k] = s;
  }
  return out;
};
const assign = r => {
  const s = score(r.text);
  if (!Object.keys(s).length) return r.rating >= 4 ? 'features' : 'reliability';
  let best = T.THEME_ORDER[0];
  for (const k of T.THEME_ORDER) if ((s[k] || 0) > (s[best] || 0)) best = k;
  return best;
};
const buckets = {};
for (const r of reviews) (buckets[assign(r)] ||= []).push(r);
const themes = T.THEME_ORDER.filter(k => buckets[k]).map(k => {
  const rs = buckets[k];
  return { key: k, label: T.THEMES[k].label, count: rs.length,
           critical: rs.filter(r => r.rating <= 3).length,
           avg_rating: Math.round(10 * rs.reduce((a, r) => a + r.rating, 0) / rs.length) / 10, reviews: rs };
});
themes.sort((a, b) => b.critical - a.critical || b.count - a.count || a.avg_rating - b.avg_rating);

// ---------- quotes: one verbatim sentence per top theme ----------
function bestQuote(t, used, maxWords = 24) {
  const pats = RX[t.key];
  let pool = t.reviews.filter(r => r.rating <= 3 && !used.has(r.review_id));
  if (!pool.length) pool = t.reviews.filter(r => !used.has(r.review_id));
  pool = [...pool].sort((a, b) => b.helpful - a.helpful || a.rating - b.rating);
  for (const r of pool) {
    const sents = r.text.split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean);
    const w = s => pats.reduce((a, [re, wt]) => a + wt * hits(re, s), 0);
    const ranked = [...sents].sort((a, b) => w(b) - w(a));
    for (const s of ranked) {
      const words = s.split(/\s+/).filter(Boolean).length;
      if (words >= 6 && words <= maxWords && pats.some(([re]) => hits(re, s))) {
        return { text: s, review_id: r.review_id, rating: r.rating, date: r.date, helpful: r.helpful, theme: t.label };
      }
    }
  }
  return null;
}
const quotes = []; const used = new Set();
for (const t of themes.slice(0, 3)) {
  const q = bestQuote(t, used);
  if (q) { quotes.push(q); used.add(q.review_id); }
}

// ---------- fee confusion: names a fee AND shows a confusion cue ----------
const CUE = new RegExp(T.CONFUSION_CUES, 'i');
const FEE_RX = Object.fromEntries(Object.entries(T.FEE_TYPES).map(([k, v]) => [k, v.patterns.map(p => new RegExp(p, 'i'))]));
const feeSignals = Object.entries(T.FEE_TYPES).map(([k, v]) => ({ key: k, label: v.label, mentions: 0, confused: 0, review_ids: [] }));
for (const r of reviews) {
  const cue = CUE.test(r.text);
  for (const s of feeSignals) {
    if (FEE_RX[s.key].some(re => re.test(r.text))) {
      s.mentions++;
      if (cue) { s.confused++; s.review_ids.push(r.review_id); }
    }
  }
}
feeSignals.sort((a, b) => b.confused - a.confused || b.mentions - a.mentions);
const fee = feeSignals[0].confused > 0 ? feeSignals[0] : null;

return [{ json: {
  n_reviews: n, window: { start: reviews[n - 1].date, end: reviews[0].date }, weeks: WEEKS,
  themes: themes.map(({ reviews, ...t }) => t),
  top_themes: themes.slice(0, 3).map(({ reviews, ...t }) => t),
  quotes, fee_signals: feeSignals, fee,
  fee_issue: fee ? `${fee.label}: ${fee.confused} of ${n} reviews say the charge was not shown or not clear before it was deducted.`
                 : 'No recurring fee confusion detected in this window.',
} }];
