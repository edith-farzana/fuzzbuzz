const $ = (q) => document.querySelector(q);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const { funnel: F, agent: A, cases: CASES, rules } = DATA;
const NAMES = { what_it_does: 'What it does', industry: 'Industry', employees: 'Employees', headquarters: 'Head office', parent_company: 'Owner', accounting_software: 'Accounting software', customers: 'Customers' };
const host = (url) => url ? new URL(url).hostname.replace(/^www\./, '') : 'hidden here';
// "450(2017)" reads better as "450 employees (2017)"
CASES.forEach((c) => c.claims.forEach((x) => { if (x.fact === 'employees') x.claim = x.claim.replace(/^([\d,+]+)\s*(\(\d{4}\))?$/, (_, n, y) => `${n} employees${y ? ` ${y}` : ''}`); }));
const fact = (c, name) => c.claims.find((x) => x.fact === name);
const link = (url, text) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : '<span class="hush">Link hidden here</span>';

// Logos name the tools used. Trademarks belong to their owners.
const LOGO = {
  python: '<path fill="#3776ab" d="M14.25.18l.9.2.73.26.59.3.45.32.34.34.25.34.16.33.1.3.04.26.02.2-.01.13V8.5l-.05.63-.13.55-.21.46-.26.38-.3.31-.33.25-.35.19-.35.14-.33.1-.3.07-.26.04-.21.02H8.77l-.69.05-.59.14-.5.22-.41.27-.33.32-.27.35-.2.36-.15.37-.1.35-.07.32-.04.27-.02.21v3.06H3.17l-.21-.03-.28-.07-.32-.12-.35-.18-.36-.26-.36-.36-.35-.46-.32-.59-.28-.73-.21-.88-.14-1.05-.05-1.23.06-1.22.16-1.04.24-.87.32-.71.36-.57.4-.44.42-.33.42-.24.4-.16.36-.1.32-.05.24-.01h.16l.06.01h8.16v-.83H6.18l-.01-2.75-.02-.37.05-.34.11-.31.17-.28.25-.26.31-.23.38-.2.44-.18.51-.15.58-.12.64-.1.71-.06.77-.04.84-.02 1.27.05z"/><path fill="#ffd43b" d="M21.04 6.11l.28.06.32.12.35.18.36.27.36.35.35.47.32.59.28.73.21.88.14 1.04.05 1.23-.06 1.23-.16 1.04-.24.86-.32.71-.36.57-.4.45-.42.33-.42.24-.4.16-.36.09-.32.05-.24.02-.16-.01h-8.22v.82h5.84l.01 2.76.02.36-.05.34-.11.31-.17.29-.25.25-.31.24-.38.2-.44.17-.51.15-.58.13-.64.09-.71.07-.77.04-.84.01-1.27-.04-1.07-.14-.9-.2-.73-.25-.59-.3-.45-.33-.34-.34-.25-.34-.16-.33-.1-.3-.04-.25-.02-.2.01-.13v-5.34l.05-.64.13-.54.21-.46.26-.38.3-.32.33-.24.35-.2.35-.14.33-.1.3-.06.26-.04.21-.02.13-.01h5.84l.69-.05.59-.14.5-.21.41-.28.33-.32.27-.35.2-.36.15-.36.1-.35.07-.32.04-.28.02-.21V6.07h2.09l.14.01z"/>',
  gemini: '<path fill="#3b78e7" d="M12 0c0 6.6-5.4 12-12 12 6.6 0 12 5.4 12 12 0-6.6 5.4-12 12-12-6.6 0-12-5.4-12-12z"/>',
  ads: '<g fill="none" stroke="#18211b" stroke-width="1.5"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V4h6v3M3 12h18"/></g>',
  rank: '<path fill="none" stroke="#5f6b62" stroke-width="1.5" d="M4 6h16M4 12h11M4 18h6"/>',
  mail: '<g fill="none" stroke="#5f6b62" stroke-width="1.5"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></g>',
};
const logo = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true">${LOGO[name]}</svg>`;
const ARROW = '<svg viewBox="0 0 28 12" aria-hidden="true"><line x1="0" y1="6" x2="22" y2="6"/><path d="m20 2 5 4-5 4"/></svg>';
document.querySelectorAll('[data-logo]').forEach((el) => { el.innerHTML = logo(el.dataset.logo); });
document.querySelectorAll('[data-arrow]').forEach((el) => { el.innerHTML = ARROW; });

// Menu on small screens
const menu = $('.menu'), links = $('#links');
const setMenu = (open) => { links.classList.toggle('open', open); menu.setAttribute('aria-expanded', open); };
menu.onclick = () => setMenu(!links.classList.contains('open'));
links.onclick = () => setMenu(false);

// Signal rules, the same patterns filter_ads.py uses
const find = (pattern, text) => (text.match(new RegExp(pattern, 'i')) || [''])[0];
function judge(line) {
  const work = find(rules.sending, line), asks = find(rules.wanted, line), trouble = find(rules.rejections, line);
  const level = work && !asks ? (trouble ? 3 : 2) : asks ? 1 : 0;
  return { work, asks, trouble, level };
}
const best = (c) => [...c.evidence].sort((a, b) => judge(b).level - judge(a).level)[0];

// Hero: one real case
const star = CASES.find((c) => c.company === 'Company A') || CASES[0];
{
  const line = best(star), word = judge(line).trouble;
  const shown = ['employees', 'industry', 'accounting_software'].map((n) => fact(star, n)).filter(Boolean);
  const proof = shown[0];
  $('#hero-file').innerHTML = `<span class="stamp">Proved</span>
    <div class="row"><small>Company</small><p class="title">${esc(star.company)}</p></div>
    <div class="row"><small>In: what its job ad says, in my words</small><p>${esc(line).replace(esc(word), `<mark>${esc(word)}</mark>`)}</p></div>
    <div class="row"><small>Worked out: signal level</small><p>${star.signal} of 3, ${esc(star.why)}</p></div>
    <div class="row"><small>Out: facts with proof</small><table>${shown.map((c) => `<tr><td>${NAMES[c.fact]}</td><td>${esc(c.claim)}</td></tr>`).join('')}
    </table></div>`;
}

// Flow
const STAGES = [
  { t: 'Job ads', s: 'Greenhouse, Lever, Ashby', n: `${F.jobs} jobs`, l: 'ads', i: 'Public job boards that companies use to hire.', p: 'I only read ads that the boards publish openly. I left out LinkedIn and Indeed because they do not allow automated reading.', o: `${F.links} links, which came down to ${F.jobs} separate jobs.`, w: 'Input to the whole system' },
  { t: 'Find', s: 'Firecrawl and Python', n: `${F.ads} ads`, l: 'python', i: 'My 24 searches, such as “submit invoices customer portals Ariba”.', p: 'Firecrawl finds the links. Python opens each ad on its own job board, checks that it is still open, and looks for a line that joins invoices to a portal.', o: `${F.ads} ads that show the problem.`, w: 'Code: <code>find_ads.py</code>. Output: <code>data/ads.csv</code>' },
  { t: 'Filter', s: 'Python rules', n: `${F.companies} companies`, l: 'python', i: `${F.ads} ads.`, p: 'I remove recruiters, companies that sell this kind of tool, and old ads. I merge ads from the same company, then give each one a signal level from 1 to 3.', o: `${F.companies} companies, each with a written reason.`, w: 'Code: <code>filter_ads.py</code>. Output: <code>data/companies.csv</code> and <code>data/removed.csv</code>' },
  { t: 'Research agent', s: 'Gemini and Firecrawl', n: `${A.kept} proved facts`, l: 'gemini', i: `${F.companies} companies and their job ads.`, p: 'My AI agent looks for seven facts about each company. It chooses its own searches and pages. Code and a second AI check each claim.', o: `${A.kept} facts, each with an exact quote and a link.`, w: 'Code: <code>research.py</code>. Output: <code>data/research.csv</code>' },
  { t: 'Rank', s: 'Python scoring', n: `${DATA.ranking.filter((r) => r.band === 'Contact first').length} to contact first`, l: 'rank', i: 'Signal levels and proved facts.', p: 'I score each company out of 100 for how likely it is to need help. Anything I couldn’t prove earns no points.', o: `${F.companies} companies in order, each with a reason.`, w: 'Code: <code>rank.py</code>. Output: <code>data/ranking.csv</code>' },
  { t: 'Draft', s: 'Gemini, then a person', n: `${DATA.drafts.length} drafts`, l: 'mail', i: 'The top companies, their job ads and what the seller does.', p: 'The AI writes a short email. Code checks the wording, a second AI checks the facts, and then a person decides.', o: `${DATA.drafts.length} drafts. Nothing can be sent from this project.`, w: 'Code: <code>drafts.py</code>. Output: <code>data/drafts.json</code>' },
];
$('#belt').innerHTML = STAGES.map((s, i) => `${i ? `<span class="arrow${s.later ? ' off' : ''}">${ARROW}</span>` : ''}<button role="tab" data-i="${i}" class="${s.later ? 'later' : ''}"><span class="logo">${logo(s.l)}</span><b>${s.t}</b><span class="t">${s.s}</span><span class="n">${s.n}</span></button>`).join('');
function openStage(i) {
  document.querySelectorAll('#belt button').forEach((b, n) => b.setAttribute('aria-selected', n === i));
  const s = STAGES[i];
  $('#stage').innerHTML = `<div><span class="k">What goes in</span><p>${s.i}</p></div><div><span class="k">What happens</span><p>${s.p}</p></div><div><span class="k">What comes out</span><p>${s.o}</p></div><p class="wide">${s.w}</p>`;
  placeStage();
}
// On a phone the details open right under the stage that was tapped
const narrow = matchMedia('(max-width: 960px)');
function placeStage() {
  const chosen = $('#belt [aria-selected=true]');
  (narrow.matches ? chosen : $('#belt')).after($('#stage'));
}
narrow.onchange = placeStage;
$('#belt').onclick = (e) => { const b = e.target.closest('[role=tab]'); if (b) openStage(+b.dataset.i); };
openStage(3);

// Funnel
const open = F.jobs - F.closed;
$('#funnel').innerHTML = [
  [F.links, 'Links from 24 searches', 'Starting point'],
  [F.jobs, 'Separate jobs', `${F.links - F.jobs} were repeats or not a single job`],
  [open, 'Still open', `${F.jobs} − ${F.closed} closed`],
  [F.ads, 'Ads that show the problem', `${open} − ${F.not_finance} not finance jobs − ${F.no_line} with no invoice portal line − ${F.pays} that pays bills`],
  [F.companies, 'Companies', `${F.ads} − ${F.removed} removed − ${F.ads - F.removed - F.companies} merged into the same company`],
].map(([n, name, less]) => `<div><span class="num">${n}</span><span>${name}</span><span class="bar-cell"><span class="bar" style="width:${(n / F.links) * 100}%"></span></span><span class="less">${less}</span></div>`).join('');

// Signal level
const picker = $('#picker'), box = $('#line');
picker.innerHTML = CASES.map((c, i) => `<option value="${i}">${esc(c.company)}</option>`).join('');
function work() {
  const { work: w, asks, trouble, level } = judge(box.value);
  const row = (q, yes, found, none) => `<div class="check"><b>${q}</b><b>${yes ? 'Yes' : 'No'}</b><span>${found ? `found “${esc(found)}”` : none}</span></div>`;
  const why = ['No signal in this line', 'The ad only asks for experience', 'Invoice portals are part of the job', 'Staff deal with rejected or disputed invoices'][level];
  $('#working').innerHTML = row('Is it about sending invoices?', w, w, 'no invoice or billing words') + row('Does it only ask for experience?', asks, asks, 'it describes real work')
    + row('Are invoices rejected or disputed?', trouble, trouble, 'no trouble words') + `<div class="level"><b>${level}</b><span>${why}</span></div>`;
}
picker.onchange = () => { box.value = best(CASES[picker.value]); work(); };
box.oninput = work;
picker.value = CASES.indexOf(star); picker.onchange();

// Claims
$('#sum').innerHTML = [[A.tried, 'claims my agent tried to record'], '−', [A.code, 'refused by code'], '−', [A.second + A.recheck, 'rejected by the second AI or a later recheck'], '−', [A.replaced, 'replaced by another version of the same fact'], '=', [A.kept, 'facts kept, each with a source', 'end']]
  .map((x) => (typeof x === 'string' ? `<i>${x}</i>` : `<div class="${x[2] || ''}"><b>${x[0]}</b><span>${x[1]}</span></div>`)).join('');
$('#sum-note').textContent = `${F.companies} companies × ${DATA.facts.length} facts = ${A.possible} possible facts. My agent proved ${A.kept}, which is ${Math.round((A.kept / A.possible) * 100)}%. I left the rest blank. This is how much it found, not how accurate it is. For accuracy I still need to check 50 companies by hand.`;

// Replay
const picked = $('#case'), play = $('#play'), list = $('#steps');
picked.innerHTML = CASES.map((c, i) => `<option value="${i}">${esc(c.company)}</option>`).join('');
let timer = 0, at = 0;
const LABEL = { search_web: 'Search', read_page: 'Open page', record: 'Claim' };
const stepRow = (s) => `<li class="${s.ok ? '' : 'no'}"><code>${LABEL[s.tool]}</code><div>${s.fact ? `${esc(NAMES[s.fact] || s.fact)}: ` : ''}${esc(s.input)}${s.quote ? `<q>${esc(s.quote)}</q>` : ''}</div><em>${s.ok ? '' : 'Refused: '}${esc(s.result)}</em></li>`;
function draw() {
  const c = CASES[picked.value], done = at >= c.steps.length;
  list.innerHTML = c.steps.slice(0, at).map(stepRow).join('');
  if (!done) list.scrollTop = list.scrollHeight;
  $('#count').textContent = done ? `${c.steps.length} steps` : `${at} of ${c.steps.length} steps`;
  const seen = new Set(c.steps.slice(0, at).filter((s) => s.tool === 'record' && s.ok).map((s) => s.fact));
  $('#claims').innerHTML = DATA.facts.map((name) => {
    const x = fact(c, name);
    if (!x || (!done && !seen.has(name))) return `<p class="blank">${NAMES[name]}: ${done ? 'no proof passed, left blank' : 'looking'}</p>`;
    return `<div class="claim"><span class="k">${NAMES[name]}</span><p>${esc(x.claim)}</p>${x.caution ? `<p class="warn">Caution: ${esc(x.caution)}</p>` : ''}</div>`;
  }).join('');
  $('#rejected').innerHTML = done && c.rejected.length ? `<details><summary>${c.rejected.length} rejected after the first check</summary>${c.rejected.map((x) => `<div class="claim"><span class="k">${NAMES[x.fact]}</span><p>${esc(x.claim)}</p><p class="warn">${esc(x.reason)}</p></div>`).join('')}</details>` : '';
}
function stop() { clearInterval(timer); timer = 0; play.textContent = 'Play the run'; }
function show(i) {
  stop(); picked.value = i;
  const c = CASES[i]; at = c.steps.length;
  $('#case-meta').innerHTML = `Signal ${c.signal} of 3. Researched with ${esc(c.model.replace(' + ', ', then '))}`;
  $('#case-input').innerHTML = '<p>A finance job ad. In my own words, it says:</p>' + c.evidence.map((l) => `<p>${esc(l)}</p>`).join('');
  draw(); list.scrollTop = 0;
}
picked.onchange = () => show(+picked.value);
play.onclick = () => {
  const total = CASES[picked.value].steps.length;
  if (timer) { stop(); return; }
  if (at >= total) at = 0;
  play.textContent = 'Pause';
  timer = setInterval(() => { at += 1; draw(); if (at >= total) stop(); }, 700);
  draw();
};
show(CASES.indexOf(star));

// Results
$('#rows').innerHTML = CASES.map((c, i) => {
  const cell = (n) => { const x = fact(c, n); return x ? `<div>${esc(x.claim)}${x.caution ? `<small>${esc(x.caution)}</small>` : ''}</div>` : '<div><small>No proof passed</small></div>'; };
  return `<tr><td><button data-i="${i}">${esc(c.company)}</button><small>${esc(c.job)}</small></td><td data-k="Signal"><div>${c.signal} of 3</div></td><td data-k="Employees">${cell('employees')}</td><td data-k="Industry">${cell('industry')}</td><td data-k="Software">${cell('accounting_software')}</td><td data-k="Facts proved"><div>${c.claims.length} of ${DATA.facts.length}<span class="squares">${DATA.facts.map((n) => `<i class="${fact(c, n) ? 'on' : ''}" title="${NAMES[n]}"></i>`).join('')}</span></div></td></tr>`;
}).join('');
$('#rows').onclick = (e) => { const b = e.target.closest('button'); if (b) { show(+b.dataset.i); $('#agent').scrollIntoView(); } };
$('#finding').textContent = 'Two of the ads already name a tool for this work. So these two already know they have this problem. I would ask them what their current tool still leaves for people to do.';

// Ranking
const POINTS = { signal: 'Signal in the job ad', industry: 'Industry', software: 'Accounting software', portals: 'Portals named', size: 'Company size', recent: 'How recent the ad is' };
$('#ranks').innerHTML = DATA.ranking.map((r, i) => `<details${i ? '' : ' open'}><summary><span class="place">${i + 1}</span><span class="who"><b>${esc(r.company)}</b><small>${r.band}</small></span><span class="score">${r.score}</span><span class="meter"><i style="width:${Math.max(r.score, 0)}%" class="${r.band === 'Contact first' ? 'first' : ''}"></i></span><span class="why">${esc(r.reason)}${r.watch ? `<small>Watch out: ${esc(r.watch)}</small>` : ''}</span></summary>
  <table><tbody>${r.points.map(([n, got, max, why]) => `<tr><td>${POINTS[n]}</td><td class="got">${got < 0 ? `−${-got}` : got} of ${max}</td><td>${esc(why)}</td></tr>`).join('')}<tr class="total"><td>Total</td><td class="got">${r.score} of 100</td><td></td></tr></tbody></table></details>`).join('');
$('#rank-note').textContent = `Scored on ${new Date(DATA.scored_on).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })}. The industries, software, portals and the range of 50 to 2,500 staff are my own choices. Without that range, the top four stay the same, but fifth and sixth swap places. I chose the weights myself, and I haven’t tested them against real sales yet.`;

// Drafts
const STATUS = { waiting: 'Waiting for approval', approved: 'Approved', rejected: 'Rejected' };
function openDraft(i) {
  const d = DATA.drafts[i];
  document.querySelectorAll('#mail-list button').forEach((b, n) => b.setAttribute('aria-selected', n === i));
  $('#letter').innerHTML = `<span class="stamp ${d.status}">${STATUS[d.status]}</span><p class="k">To: ${esc(d.to)}</p><h3>${esc(d.subject)}</h3><p class="body">${esc(d.body)}</p>`;
  const seen = new Set();
  $('#used').innerHTML = `<h3>What the AI was allowed to use</h3>${d.used.map((u) => `<div><span class="k">${esc(u.kind[0].toUpperCase() + u.kind.slice(1))}</span><p>${esc(u.text)}</p>${seen.has(u.source) ? '' : (seen.add(u.source), link(u.source, `Source: ${host(u.source)}`))}</div>`).join('')}<div><span class="k">Checks</span><p>${d.refused.length ? `Refused ${d.refused.length === 1 ? 'once' : `${d.refused.length} times`} before it passed` : 'Passed on the first try'}</p>${d.refused.map((x) => `<p class="refused">${esc(x)}</p>`).join('')}</div>`;
}
$('#mail-list').innerHTML = DATA.drafts.map((d, i) => `<button role="tab" data-i="${i}"><b>${esc(d.company)}</b><span>${STATUS[d.status]}</span></button>`).join('');
$('#mail-list').onclick = (e) => { const b = e.target.closest('button'); if (b) openDraft(+b.dataset.i); };
if (DATA.drafts.length) openDraft(0);

// Work
$('#parts').innerHTML = [
  ['Choosing the signal', 'I looked for a clue anyone can see: companies hiring people to handle invoice portals.', 'README.md'],
  ['Finding the ads', 'Search terms, job board feeds, and rules that separate companies sending invoices from companies paying them.', 'find_ads.py'],
  ['Filtering and signal levels', 'Removing poor leads, and scoring each ad from its own words.', 'filter_ads.py'],
  ['The research agent', 'Its instructions, tools, limits, and what it does when a model is busy.', 'research.py'],
  ['Checking the AI', 'Code that compares every quote with the page, and a second model that judges the claim.', 'research.py'],
  ['Ranking', 'A score out of 100, with the reason for every point. The industries, software and portals are a list I set.', 'rank.py'],
  ['Email drafts and approval', 'Rules for what an email may say, and an approval that is cancelled if the text changes afterwards.', 'drafts.py'],
  ['The MCP server', 'It lets an AI assistant look up my ranking, facts, drafts and signal rules. It can only read, so it can never approve or send an email.', 'mcp_server.py'],
  ['Testing', `${DATA.tests} automatic tests, many written after a real mistake.`, 'tests'],
].map(([t, p, f]) => `<div><h3>${t}</h3><p>${p}</p><code>${f}</code></div>`).join('');
$('#faults').innerHTML = [
  ['A portal company’s own job ad was kept because its privacy notice named the portal', 'A company’s own name and small print no longer count'],
  ['An ad asking for NetSuite experience became “uses NetSuite”', 'It now says “job ad asks for NetSuite”, with a caution'],
  ['“Will acquire” became “owns”', 'A planned deal cannot be recorded as ownership'],
  ['A count of licensed experts was recorded as the number of employees', 'The quote must say it counts staff'],
  ['A 2017 employee count looked current', 'Facts two or more years old carry a warning'],
].map(([a, b]) => `<div><div>${a}</div><div>${b}</div></div>`).join('');
