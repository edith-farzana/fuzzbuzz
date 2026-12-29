const $ = (q) => document.querySelector(q);
// The main page and the details page share this file, so each part is only filled where it exists
const put = (q, html) => { const el = $(q); if (el) el.innerHTML = html; };
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const { funnel: F, agent: A, cases, ranking, drafts } = DATA;
const link = (url, text) => url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : '<span class="hush">Link hidden here</span>';
const host = (url) => url ? new URL(url).hostname.replace(/^www\./, '') : 'hidden here';
const cap = (t) => t && t[0].toUpperCase() + t.slice(1);
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const small = matchMedia('(max-width: 960px)');
const first = ranking.filter((r) => r.band === 'Contact first').length;
const refused = A.code + A.second + A.recheck;
const unmatched = ranking.filter((r) => r.points.find((p) => p[0] === 'industry')[1] === 0).length, T = DATA.ai_check;
const N = { ...F, tried: A.tried, kept: A.kept, refused, first, unmatched, tested: T.checked, agreed: T.kept.right, picked: T.kept.checked, passed: T.close.right + T.other.right, skipped: T.close.checked + T.other.checked, unsure: T.not_sure, needs: DATA.tasks[0].ads.length };
document.querySelectorAll('[data-n]').forEach((el) => { el.textContent = N[el.dataset.n]; });

const menu = $('.menu'), links = $('#links');
const setMenu = (open) => { links.classList.toggle('open', open); menu.setAttribute('aria-expanded', open); };
menu.onclick = () => setMenu(!links.classList.contains('open'));
links.onclick = () => setMenu(false);

// The word "Fuzz" grows fur that leans away from the pointer. Without canvas or fonts it stays a plain word.
(async () => {
  if (!$('#fuzz')) return;
  const box = $('#fuzz'), canvas = box.querySelector('canvas'), ctx = canvas.getContext('2d');
  const shades = ['#b93616', '#d94420', '#f2542d', '#ff7148', '#ff9169'];
  let hairs = [], base = null, pad = 0, w = 0, h = 0, mouse = null, running = false;
  await document.fonts.load('100px "Bagel Fat One"', 'Fuzz').catch(() => {});

  function grow() {
    const size = parseFloat(getComputedStyle(box).fontSize), ratio = Math.min(devicePixelRatio || 1, 2);
    pad = size * .16;
    w = Math.ceil(box.offsetWidth + pad * 2); h = Math.ceil(box.offsetHeight + pad * 2);
    const map = document.createElement('canvas'), m = map.getContext('2d', { willReadFrequently: true });
    map.width = w; map.height = h;
    m.font = `${size}px "Bagel Fat One"`;
    // Put the letters exactly where the browser put the real ones
    const t = m.measureText('Fuzz'), up = t.fontBoundingBoxAscent, down = t.fontBoundingBoxDescent;
    m.fillStyle = shades[1];
    m.fillText('Fuzz', pad, pad + (box.offsetHeight - up - down) / 2 + up);
    const dots = m.getImageData(0, 0, w, h).data, step = Math.max(2.5, size / 62);
    hairs = []; base = map;
    for (let y = 0; y < h; y += step) for (let x = 0; x < w; x += step) {
      const px = x + (Math.random() - .5) * step, py = y + (Math.random() - .5) * step;
      if ((dots[(Math.round(py) * w + Math.round(px)) * 4 + 3] || 0) < 128) continue;
      const lean = Math.sin(px / size * 5) * .7 + Math.cos(py / size * 6) * .6 + 1.2 + (Math.random() - .5) * 1.5;
      const long = size * (.035 + Math.random() * .045);
      hairs.push({ x: px, y: py, dx: Math.cos(lean) * long, dy: Math.sin(lean) * long, ox: 0, oy: 0, c: Math.floor(Math.random() * 5) });
    }
    hairs.sort((a, b) => a.c - b.c + (Math.random() - .5) * 3);
    canvas.width = w * ratio; canvas.height = h * ratio;
    Object.assign(canvas.style, { width: `${w}px`, height: `${h}px`, left: `${-pad}px`, top: `${-pad}px` });
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.lineCap = 'round'; ctx.lineWidth = Math.max(1.2, size / 95);
    box.classList.add('on');
    draw();
  }
  function draw() {
    const reach = h * .3;
    let moving = false;
    ctx.clearRect(0, 0, w, h);
    ctx.drawImage(base, 0, 0, w, h); // the solid word underneath keeps it readable
    for (const s of hairs) {
      let tx = 0, ty = 0;
      if (mouse) {
        const ax = s.x - mouse.x, ay = s.y - mouse.y, d = Math.hypot(ax, ay) || 1;
        if (d < reach) { const push = (1 - d / reach) * h * .085; tx = ax / d * push; ty = ay / d * push; }
      }
      s.ox += (tx - s.ox) * .16; s.oy += (ty - s.oy) * .16;
      if (Math.abs(tx - s.ox) + Math.abs(ty - s.oy) > .1) moving = true;
      ctx.strokeStyle = shades[s.c];
      ctx.beginPath(); ctx.moveTo(s.x, s.y);
      ctx.quadraticCurveTo(s.x + s.dx * .6 + s.ox * .2, s.y + s.dy * .3 + s.oy * .2, s.x + s.dx + s.ox, s.y + s.dy + s.oy);
      ctx.stroke();
    }
    return moving;
  }
  function wake() {
    if (running || calm.matches) return;
    running = true;
    const tick = () => { if (draw()) requestAnimationFrame(tick); else running = false; };
    requestAnimationFrame(tick);
  }
  $('.hero').addEventListener('pointermove', (e) => {
    const r = canvas.getBoundingClientRect();
    mouse = { x: e.clientX - r.left, y: e.clientY - r.top }; wake();
  });
  $('.hero').addEventListener('pointerleave', () => { mouse = null; wake(); });
  let wait, last = innerWidth;
  addEventListener('resize', () => { if (innerWidth === last && small.matches) return; last = innerWidth; clearTimeout(wait); wait = setTimeout(grow, 120); });
  grow();
  // One stroke across the word on load, so people notice it can be touched
  if (!calm.matches) {
    const start = performance.now();
    const comb = (now) => {
      const t = (now - start - 500) / 1100;
      if (t > 1) { mouse = null; wake(); return; }
      if (t > 0) { mouse = { x: t * w, y: h * (.5 + Math.sin(t * 9) * .15) }; wake(); }
      requestAnimationFrame(comb);
    };
    requestAnimationFrame(comb);
  }
})();

// Links used more than once
const file = (name, text) => `<a href="files/${name}" target="_blank" rel="noopener">${text}</a>`;
const data = (tab, text) => $('#sources') ? `<a href="#sources" data-tab="${tab}">${text}</a>` : `<a href="details.html?tab=${tab}#sources">${text}</a>`;
const bullets = (list) => `<ul>${list.map((x) => `<li>${x}</li>`).join('')}</ul>`;

// Try it: the same rules filter_ads.py uses
const LEVEL = [['No clue here', 'This line doesn’t say anything about sending invoices.'], ['A small clue', 'They ask for experience with this kind of work. Worth a look.'], ['A good clue', 'Sending invoices or billing is part of the job here.'], ['A strong clue', 'Someone here deals with rejected or disputed invoices. That’s who FuzzBuzz looks for.']];
const TRY = [['Strong clue', star => star.evidence[0]], ['Small clue', () => 'Experience with Coupa or Ariba portals preferred.'], ['No clue', () => 'Plan the team lunch every Friday.']];
function check() {
  const text = $('#line').value, hit = (k) => (text.match(new RegExp(DATA.rules[k], 'i')) || [''])[0];
  const work = hit('sending'), asks = hit('wanted'), trouble = hit('rejections');
  const level = work && !asks ? (trouble ? 3 : 2) : asks ? 1 : 0;
  const why = [work, asks, trouble].filter(Boolean);
  $('#answer').innerHTML = text.trim() ? `<p class="big">${level} of 3</p><h3>${LEVEL[level][0]}</h3><p>${LEVEL[level][1]}</p>${why.length ? `<p>Words it noticed: ${why.map((w) => `<mark>${esc(w)}</mark>`).join(' ')}</p>` : ''}<p>${file('filter_ads.py.txt', 'See the rule it used')}</p>` : '<h3>Paste a line to start</h3>';
}
if ($('#line')) $('#line').oninput = check;

// The trail: one real company, five stops
const LOGO = {
  Python: '<path fill="#3776ab" d="M14.25.18l.9.2.73.26.59.3.45.32.34.34.25.34.16.33.1.3.04.26.02.2-.01.13V8.5l-.05.63-.13.55-.21.46-.26.38-.3.31-.33.25-.35.19-.35.14-.33.1-.3.07-.26.04-.21.02H8.77l-.69.05-.59.14-.5.22-.41.27-.33.32-.27.35-.2.36-.15.37-.1.35-.07.32-.04.27-.02.21v3.06H3.17l-.21-.03-.28-.07-.32-.12-.35-.18-.36-.26-.36-.36-.35-.46-.32-.59-.28-.73-.21-.88-.14-1.05-.05-1.23.06-1.22.16-1.04.24-.87.32-.71.36-.57.4-.44.42-.33.42-.24.4-.16.36-.1.32-.05.24-.01h.16l.06.01h8.16v-.83H6.18l-.01-2.75-.02-.37.05-.34.11-.31.17-.28.25-.26.31-.23.38-.2.44-.18.51-.15.58-.12.64-.1.71-.06.77-.04.84-.02 1.27.05z"/><path fill="#ffd43b" d="M21.04 6.11l.28.06.32.12.35.18.36.27.36.35.35.47.32.59.28.73.21.88.14 1.04.05 1.23-.06 1.23-.16 1.04-.24.86-.32.71-.36.57-.4.45-.42.33-.42.24-.4.16-.36.09-.32.05-.24.02-.16-.01h-8.22v.82h5.84l.01 2.76.02.36-.05.34-.11.31-.17.29-.25.25-.31.24-.38.2-.44.17-.51.15-.58.13-.64.09-.71.07-.77.04-.84.01-1.27-.04-1.07-.14-.9-.2-.73-.25-.59-.3-.45-.33-.34-.34-.25-.34-.16-.33-.1-.3-.04-.25-.02-.2.01-.13v-5.34l.05-.64.13-.54.21-.46.26-.38.3-.32.33-.24.35-.2.35-.14.33-.1.3-.06.26-.04.21-.02.13-.01h5.84l.69-.05.59-.14.5-.21.41-.28.33-.32.27-.35.2-.36.15-.36.1-.35.07-.32.04-.28.02-.21V6.07h2.09l.14.01z"/>',
  Gemini: '<path fill="#3b78e7" d="M12 0c0 6.6-5.4 12-12 12 6.6 0 12 5.4 12 12 0-6.6 5.4-12 12-12-6.6 0-12-5.4-12-12z"/>',
};
const tool = (t) => `<span>${LOGO[t] ? `<svg viewBox="0 0 24 24" aria-hidden="true">${LOGO[t]}</svg>` : ''}${t}</span>`;
const FACT_NAME = { employees: 'Size', industry: 'Industry', accounting_software: 'Software' };
const star = cases.find((c) => c.company === 'Company A'), rank = ranking.find((r) => r.company === star.company);
const mail = drafts.find((d) => d.company === star.company);
const fact = (name) => star.claims.find((c) => c.fact === name);
const POINTS = { signal: 'Clue in the ad', industry: 'Industry', software: 'Software', portals: 'Portals named', size: 'Company size', recent: 'Fresh ad' };
const ARROW = '<svg viewBox="0 0 48 20" aria-hidden="true"><path d="M2 10h42M36 3l8 7-8 7"/></svg>';
const stops = [
  { h: 'I looked for a cry for help', p: 'When invoices keep getting stuck, companies hire someone to chase them. So their job ad gives them away. A clue like this is called an <mark>intent signal</mark>, and collecting them is <mark>lead sourcing</mark>.',
    u: ['Python', 'Firecrawl'], b: 'Public job ads on Greenhouse, Lever and Ashby', k: [data('jobs', `What happened to all ${F.jobs} jobs`), file('find_ads.py.txt', 'Code')], big: [F.jobs, F.ads], c: `jobs checked, ads with the clue`,
    s: `<p class="who">${esc(star.company)}, ${esc(star.job)}</p><p>In my own words: <mark>${esc(star.evidence[0])}</mark></p>` },
  { h: 'I crossed out the wrong ones', p: 'Some ads were from recruiters, too old, or about something else. Keeping only the good ones is <mark>lead qualification</mark>. A picture of your perfect customer is an <mark>ICP</mark>, short for ideal customer profile.',
    u: ['Python'], b: 'The words in each ad. No AI guessing here', k: [file('filter_ads.py.txt', 'Code')], big: [F.ads, F.companies], c: 'ads left, companies kept',
    s: '<p class="who">Crossed out</p><ul><li>An ad that was over 180 days old</li><li>A recruiter hiring for someone else</li><li>A company with portals, but not for sending invoices</li></ul>' },
  { h: 'I sent an AI to do the homework', p: `What do they do? How big are they? Who owns them? My <mark>AI agent</mark> looked it all up, which is called <mark>lead enrichment</mark>. My rule was simple: no link, no fact.`,
    u: ['Gemini', 'Firecrawl', 'Python'], b: 'Company websites and other public pages', k: [data('facts', `The ${A.kept} facts, by type`), file('research.py.txt', 'Code')], big: [A.tried, A.kept], c: 'facts the AI offered, facts I kept',
    s: `<p class="who">What it proved about ${esc(star.company)}</p><ul>${['employees', 'industry', 'accounting_software'].map(fact).filter(Boolean).map((c) => `<li>${FACT_NAME[c.fact]}: ${esc(c.claim)}</li>`).join('')}</ul><p class="line">I keep the quotes and links private</p>` },
  { h: 'I gave everyone marks out of 100', p: 'More marks for a stronger clue, an industry on my list and software that’s easy to connect to. This is <mark>lead scoring</mark>. It tells you who to call first, which is <mark>account prioritization</mark>.',
    u: ['Python'], b: 'The job ad, the proved facts, and my list of industries and software', k: [data('scores', 'All scores'), file('rank.py.txt', 'Code')], big: [F.companies, first], c: 'companies scored, worth calling first',
    s: `<p class="who">${esc(star.company)} got ${rank.score}</p><div class="meter">${rank.points.map(([k, got, max]) => `<span>${POINTS[k]}</span><i><b style="width:${got / max * 100}%"></b></i><span>${got} of ${max}</span>`).join('')}</div>` },
  { h: 'I wrote the hello, then stopped', p: 'Every email mentions something from that company’s own ad. That’s <mark>personalized outbound</mark>. Then it waits, because a person should press send. That’s a <mark>human in the loop</mark>.',
    u: ['Gemini', 'Python'], b: 'The job ad, and a line about what the seller does', k: ['<a href="index.html#calls">All five emails and LinkedIn messages</a>', file('drafts.py.txt', 'Code')], big: [drafts.length, 0], c: 'emails drafted, emails sent',
    s: `<p class="who">Subject: ${esc(mail.subject)}</p><p>${esc(mail.body.split('\n\n')[1])}</p>` },
];
put('#stops', stops.map((s, i) => `<li class="stop"><span class="num">${i + 1}</span>
  <div class="say"><h3>${s.h}</h3><p>${s.p}</p><dl class="facts"><div><dt>What I used</dt><dd class="tools">${s.u.map(tool).join('')}</dd></div><div><dt>Where I looked</dt><dd>${s.b}</dd></div><div><dt>Check me</dt><dd class="links">${s.k.join('')}</dd></div></dl></div>
  <div class="find"><p class="big"><span>${s.big[0]}</span>${ARROW}<span>${s.big[1]}</span></p><p class="cap">${s.c}</p><div class="slip">${s.s}</div></div></li>`).join(''));

// Who to call, with the scoring notes said in plain words
const PLAIN = [[/^Staff handle rejected.*/, 'They’re hiring someone to fix rejected invoices'], [/^Invoice portals are part.*/, 'They’re hiring someone to send invoices through their customers’ websites'], [/^Asks for portal.*/, 'They want someone who has used customers’ invoice websites'],
  [/^sells software for (.*), close.*/, 'They sell software for $1'], [/^(.*), an industry .*/, 'They work in $1'], [/^uses (.*?), .*/, 'They keep their accounts in $1'], [/^the ad asks for (.*?), .*/, 'The ad asks for $1'], [/^(names .*)/, 'Their job ad $1'],
  [/^(.*?) staff( in the US)?, inside.*/, '$1 people work there$2, so they likely send a lot of invoices'], [/^(.*?) staff, but.*/, '$1 people work there, but that number is old'], [/^(.*?) staff, probably.*/, '$1 people work there, so it may be too small for now']];
PLAIN.push([/^part of a larger group.*/, 'they’re part of a bigger group, so someone else may decide'], [/^already uses (.*?), a competitor.*/, 'they already use $1, a tool like yours. Ask what still takes them time']);
const plain = (t) => { const p = PLAIN.find(([re]) => re.test(t)); return p ? t.replace(...p) : t; };
const five = ranking.slice(0, 5);
put('#contacts', five.map((r, i) => `<button data-i="${i}"><span class="face" aria-hidden="true">${esc(r.company.slice(-1))}</span>${esc(r.company)}<span class="pts">${r.score}</span></button>`).join(''));
function call(i) {
  const r = five[i], li = DATA.linkedin.find((x) => x.company === r.company), d = drafts.find((x) => x.company === r.company), c = cases.find((x) => x.company === r.company);
  document.querySelectorAll('#contacts button').forEach((b) => b.setAttribute('aria-pressed', +b.dataset.i === i));
  put('#call', `<div class="card"><div class="score"><h3>You should talk to ${esc(r.company)}</h3><p class="marks"><b>${r.score}</b> out of 100</p></div>
    <ul>${r.reason.split('; ').map((x) => `<li>${esc(cap(plain(x)))}</li>`).join('')}</ul>${r.watch ? `<p class="watch">Careful: ${esc(plain(r.watch))}</p>` : ''}<dl class="facts"><div><dt>Who to ask for</dt><dd>${esc(d.to)}</dd></div></dl></div>
    ${d ? `<details class="mail write"><summary><span class="pen">What could you say to them?</span></summary><p class="who">The email it drafts for you. Not sent</p><b>${esc(d.subject)}</b><p class="body">${esc(d.body)}</p>${li ? `<div class="linked"><p class="who">On LinkedIn, to connect</p><p>${esc(li.note)}</p><p class="who">After they accept</p><p>${esc(li.message)}</p></div>` : ''}</details>` : ''}`);
}
if ($('#contacts')) { $('#contacts').onclick = (e) => { const b = e.target.closest('button'); if (b) call(+b.dataset.i); }; call(0); }

// What the ads say about customers
const most = Math.max(...DATA.tasks.map((t) => t.ads.length));
const TASK = { 'Send invoices through portals': 'Sending invoices on their customers’ websites', 'Follow the invoice until it is paid': 'Following up until they get paid', 'Fix rejections and disputes': 'Fixing rejected or disputed invoices', 'Register on customer portals': 'Signing up on their customers’ websites', 'Chase missing purchase orders': 'Chasing missing order numbers' };
put('#tasks', DATA.tasks.map((t) => `<details><summary><span>${TASK[t.task] || t.task}</span><i aria-hidden="true"><b style="width:${t.ads.length / most * 100}%"></b></i><span class="n">${t.ads.length} of ${F.companies}</span></summary>
  <ul>${t.ads.map((a) => `<li>${esc(a.company)}</li>`).join('')}</ul></details>`).join(''));

const S = DATA.stress, firstThree = ranking.slice(0, 3), steady = Math.min(...firstThree.map((r) => S.companies[r.company].top_three)), J = DATA.ai_check;
const CRN = 'https://www.crn.com/events/gartner-7-ways-midsize-enterprises-can-future-proof-their-business';
put('#gaps', [
  ['How often is it right?', J ? `Two AI models read 50 ads from new companies, without seeing FuzzBuzz’s answers. They agreed with ${J.kept.right} of the ${J.kept.checked} it kept, and ${J.close.right + J.other.right} of the ${J.close.checked + J.other.checked} it turned down. They split or weren’t sure on ${J.not_sure}. So its picks look good, but it may be too strict and miss some companies. This was AI, not a person, so I’m also marking the same 50 by hand. ${file('ai_check.py.txt', 'How it was checked')}` : 'I don’t know yet. Next, I’ll check 50 new companies by hand, and I’ll share the result, including the mistakes.'],
  ['Are my scores just a guess?', `I chose the marks, so I tested them. I made every mark up to 50% bigger or smaller, ${S.runs.toLocaleString('en-US')} times. Each of my top three stayed there at least ${steady}% of the time. I look for mid-sized companies, and one ${link(CRN, 'published range')} for that is 100 to 1,000 people. With that range, the same three still come first. ${file('stress.json', 'See the test')}`],
  ['Does it see enough job ads?', `More than before. I started with three job boards, then added Workable and Rippling and read open ads from ${DATA.wider.companies} more companies. I’m using some of them to test FuzzBuzz, so none are in my list yet. It still misses companies that advertise somewhere else.`],
  ['Has it won a customer?', 'Not yet. I haven’t contacted any company. FuzzBuzz drafts the messages, and a person has to approve and send them.'],
  ['Is a job ad enough proof?', `No, it’s a clue. But it’s in the company’s own words. In ${DATA.clue.job} of my ${F.companies} companies, the ad says portal invoices are part of the job, and ${DATA.clue.rejected} of those mention rejected or disputed ones. An ad can’t show how many invoices are stuck. One question on a first call can: “How many of your invoices are waiting in a portal right now?”`],
  ['What if I mark an ad wrong?', `I could, so I’ll read some twice. When all 50 are done, the ones I may have got wrong come back, mixed with ones I probably got right. I won’t know which is which. I’ll share both counts, before and after. ${file('check.py.txt', 'How it works')}`],
].map(([h, p]) => `<div><h3>${h}</h3><p>${p}</p></div>`).join(''));

// Try-it examples
put('#picks', TRY.map(([name], i) => `<button data-i="${i}">${name}</button>`).join(''));
if ($('#picks')) $('#picks').onclick = (e) => { const b = e.target.closest('button'); if (b) { $('#line').value = TRY[b.dataset.i][1](star); check(); } };
if ($('#line')) { $('#line').value = star.evidence[0]; check(); }

// Every source, in one place
const FACT = { what_it_does: 'What it does', industry: 'Industry', employees: 'Size', headquarters: 'Head office', parent_company: 'Owner', accounting_software: 'Accounting software', customers: 'Customers' };
const facts = cases.flatMap((c) => c.claims.map((x) => ({ ...x, company: c.company })));
const short = (t) => { const s = t.replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[*#]+/g, '').replace(/\s+/g, ' ').trim(); return s.length > 260 ? `${s.slice(0, 260).replace(/\s\S*$/, '')}…` : s; };
const TABS = {
  jobs: ['What happened to every job', `I opened ${F.jobs} jobs from three public job boards. This is where they went.`, '', ['What happened', 'Jobs'], DATA.jobs.map((j) => [cap(j.result), j.count])],
  facts: ['Every fact, by type', `${A.kept} facts. I keep the exact words and links private.`, '', ['Company', 'Fact', 'What I can show here'], facts.map((x) => [x.company, FACT[x.fact], `${x.claim}${x.caution ? `. Careful: ${x.caution}` : ''}`])],
  scores: ['Every score', `${F.companies} companies out of 100. I chose the marks myself.`, 'ranking.csv', ['Company', 'Score', 'Why'], ranking.map((r) => [r.company, r.score, r.reason])],
  tools: ['Clay and Apollo check', 'I looked up company details in both on 29 December 2026. Some of my numbers are old or only count US staff, so different doesn’t mean I’m wrong, or that they are. If I used Clay’s numbers, one of my top three would drop out, because it’s under my minimum of 50 people there.', '', ['Company', 'Clay, next to my staff count', 'Apollo, next to my staff count'], DATA.tools.map((t) => [t.company, cap(t.clay_result), cap(t.apollo_result)])],
  mcp: ['Questions I asked my MCP server', 'I gave Gemini my four tools and let it choose which to use. Code checked each answer, and I’ve hidden the answers that name a company.', '', ['Question', 'Tool it chose', 'What it answered', 'Result'], DATA.mcp.map((q) => [q.question, q.tools.join(', ') || 'None', short(q.answer), q.passed ? 'Right' : 'Wrong'])],
};
let tab = 'jobs';
function openTab(name) {
  tab = name; $('#find').value = '';
  const [, about, csv] = TABS[name];
  $('#tabs').innerHTML = Object.entries(TABS).map(([k, t]) => `<button data-tab="${k}" aria-pressed="${k === name}">${t[0]}</button>`).join('');
  $('#about').innerHTML = `${about} ${csv ? `<a href="files/${csv}" download>Download this file</a>` : ''}`;
  fill();
}
function fill() {
  const [, , , head, list] = TABS[tab], want = $('#find').value.trim().toLowerCase();
  const found = list.filter((r) => !want || r.slice(0, 3).join(' ').toLowerCase().includes(want));
  $('#sheet').innerHTML = found.length ? `<table><thead><tr>${head.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${found.map((r) => `<tr>${r.map((c, i) => `<td>${i === 3 ? c : esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '<p class="none">Nothing matches that search</p>';
  $('#sheet').scrollTop = 0;
}
if ($('#find')) $('#find').oninput = fill;
document.addEventListener('click', (e) => { const b = e.target.closest('[data-tab]'); if (b) { openTab(b.dataset.tab); const again = $(`#tabs [data-tab="${tab}"]`); if (b.closest('#tabs')) again.focus(); } });
if ($('#sources')) { const want = new URLSearchParams(location.search).get('tab'); openTab(Object.hasOwn(TABS, want) ? want : 'jobs'); }
// The page fills itself in, so go to the linked part once it has its full height
addEventListener('load', () => { const to = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (to) to.scrollIntoView({ behavior: 'instant' }); });
put('#code', [['find_ads', 'Finds the job ads'], ['filter_ads', 'Removes the wrong ones'], ['research', 'The AI agent and its checks'], ['rank', 'Gives the scores'], ['drafts', 'Writes the emails and waits for a yes'], ['linkedin', 'Writes the LinkedIn messages'], ['customers', 'Counts what the ads ask for'], ['mcp_check', 'Tests the MCP server'], ['enrich', 'Checks my numbers with Clay and Apollo'], ['stress', 'Tests my scoring marks'], ['ai_check', 'Has two AI models check 50 ads'], ['mcp_server', 'Lets an AI assistant look things up']].map(([f, t]) => `<li>${file(`${f}.py.txt`, `${f}.py`)}<br>${t}</li>`).join(''));
