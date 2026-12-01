// STEPS 2 & 3 — Weekly pulse (<=250 words) + fee explainer (n8n Code node).
// Input: the Step 1 item. Output: the same item plus pulse_draft, explainer, word counts and an
// LLM prompt. Fee facts are fixed, checked text (from Groww's official pages) — never generated.
const T = /*TABLES*/ null;
const s1 = $input.first().json;
const cfg = $('Config').first().json;
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fmt = iso => { const [y, m, d] = iso.split('-').map(Number); return `${d} ${MON[m - 1]} ${y}`; };
const monYr = iso => { const [y, m] = iso.split('-').map(Number); return `${MON[m - 1]} ${y}`; };
const runDate = (cfg.runDate || $now.toISODate());

const wordCount = md => (md.replace(/[#>*_`|-]/g, ' ').match(/[\w₹%★'’.,/&+-]+/g) || []).length;

const top = s1.top_themes, fee = s1.fee, n = s1.n_reviews;
const L = [`# Groww Weekly Product Pulse — week ending ${fmt(runDate)}`,
           `*${n} Play Store reviews, ${fmt(s1.window.start)} – ${fmt(s1.window.end)}*`, '', '**Top themes**'];
top.forEach((t, i) => L.push(`${i + 1}. **${t.label}** — ${t.count} reviews, avg ${t.avg_rating.toFixed(1)}★: ${T.SHORT[t.key]}.`));
L.push('', '**In their words**');
for (const q of s1.quotes) L.push(`> "${q.text}" — ${q.rating}★, ${monYr(q.date)}`);
L.push('', '**Key observation**');
const crit = top.reduce((a, t) => a + t.critical, 0);
let obs = `${crit} of ${n} reviews are 1–3★ complaints in these three themes. `;
if (fee) obs += `Fee signal: ${fee.confused} reviews hit the same surprise. The DP charge and other sell deductions appear only in the contract note, so a profitable sell can look like a loss. No review mentions mutual fund exit load.`;
L.push(obs, '', '**Action ideas**');
const acts = top.slice(0, 2).map(t => T.ACTIONS[t.key]);
acts.push(fee && T.FEE_ACTION[fee.key] ? T.FEE_ACTION[fee.key] : T.ACTIONS[top[2].key]);
acts.forEach((a, i) => L.push(`${i + 1}. ${a}`));
const pulse = L.join('\n');
if (wordCount(pulse) > 250) throw new Error(`Pulse draft is ${wordCount(pulse)} words (limit 250).`);

let explainer = '', bullets = [], links = [];
if (fee && T.FEE_FACTS[fee.key]) {
  const f = T.FEE_FACTS[fee.key];
  const src = f.links.map(k => T.SOURCES[k]);
  bullets = f.bullets; links = src.map(([, u]) => u);
  explainer = [`### ${f.title}`, '', ...bullets.map(b => `- ${b}`), '',
               '**Sources:** ' + src.map(([t, u]) => `[${t}](${u})`).join(' · '), '',
               `*Last checked: ${fmt(T.LAST_CHECKED)} · Facts only — not investment advice.*`].join('\n');
}

const llm_prompt = `You edit an internal weekly product note for a product team.
Rewrite the NOTE to be sharper and easier to scan. Rules:
- Keep the exact markdown headings and section order.
- Keep every line that starts with '>' EXACTLY as it is (these are real user quotes).
- Do not add, change or compute any number, date or rating. Reuse only numbers already in the note.
- No links. No investment advice. Maximum 230 words.
Return only the rewritten note.

NOTE:
${pulse}`;

return [{ json: { ...s1, run_date: runDate, pulse_draft: pulse, pulse_draft_words: wordCount(pulse),
                  explainer, explanation_bullets: bullets, source_links: links, llm_prompt } }];
