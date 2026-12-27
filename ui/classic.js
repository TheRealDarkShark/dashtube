// DashTube, 2015 look: top bar, sidebar, home, results, shelves, channel and saved lists. The watch page is classic-watch.js.
{
const DT = window.DT;
const root = document.documentElement, body = document.body;
const on = () => root.dataset.ui === '2015';
const ROWS = 10, PER_ROW = 18;
let rowsShown = ROWS, rowsFor = null, ranked = [], names = null, namesFor = null;

const esc = s => DT.esc(s);
const hrefW = v => '#w-' + DT.enc(v.id), hrefC = cid => '#c-' + DT.enc(cid);
const addDays = (s, n) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10) + n)).toISOString().slice(0, 10);
const chName = cid => {
  if (namesFor !== DT.V || !names || !names.size) { namesFor = DT.V; names = new Map((namesFor || []).map(v => [v.cid, v.ch])); }
  return names.get(cid) || '';
};

// ---- icons ----
const svg = (d, s = 16, extra = '') => `<svg width="${s}" height="${s}" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"${extra}>${d}</svg>`;
const ICON = {
  home: svg('<path d="M8 1.5 0.8 8H3v6.5h3.7v-4h2.6v4H13V8h2.2z"/>'),
  official: svg('<path d="M8 1l2.1 4.5 4.9.6-3.6 3.4.9 4.9L8 12l-4.3 2.4.9-4.9L1 6.1l4.9-.6z"/>'),
  levels: svg('<path d="M2.5 1h2v14h-2zM5.5 2H14l-2.2 3.2L14 8.5H5.5z"/>'),
  demons: svg('<path d="M8 2l7 12H1z"/>'),
  creators: svg('<path d="M1.5 14.5l.8-3.6 8-8 2.8 2.8-8 8zM11.2 2l1-1 2.8 2.8-1 1z"/>'),
  community: svg('<path d="M5.5 2.5a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM0 14c0-3 2.5-4.5 5.500-4.500S11 11 11 14zM11.5 4a2.300 2.300 0 1 1 0 4.600 2.300 2.300 0 0 1 0-4.600zM12 14c0-2-.6-3.300-1.600-4.200 3-.9 5.600.8 5.600 4.200z"/>'),
  guides: svg('<path d="M1 2.500c2.500-.8 4.800-.5 6.500.9V14c-1.700-1.200-4-1.5-6.5-.8zM15 2.500c-2.500-.8-4.800-.5-6.500.9V14c1.7-1.2 4-1.5 6.5-.8z"/>'),
  more: svg('<path d="M1 2h14v12H1zm5 3v6l5-3z" fill-rule="evenodd"/>'),
  later: svg('<path d="M8 1a7 7 0 1 1 0 14A7 7 0 0 1 8 1zm-.9 3v4.500l3.600 2.200.9-1.500-2.700-1.600V4z" fill-rule="evenodd"/>'),
  history: svg('<path d="M1 3h14v10H1zm1.5 1.500v1.500h1.500V4.500zm0 3v1.500h1.500V7.500zm0 3V12h1.500v-1.500zm9.500-6V6h1.500V4.500zm0 3V9h1.500V7.500zm0 3V12h1.500v-1.500zM6 5v6l4.500-3z" fill-rule="evenodd"/>'),
  subs: svg('<path d="M3 1h10v1.500H3zM2 3.500h12V5H2zM1 6h14v9H1zm5 2v5l4.500-2.500z" fill-rule="evenodd"/>'),
  settings: svg('<path d="M6.800 1h2.400l.4 2 1.200.5 1.700-1.200 1.7 1.700L13 5.700l.5 1.100 2 .4v2.400l-2 .4-.5 1.200 1.200 1.700-1.700 1.700-1.700-1.200-1.200.5-.4 2H6.800l-.4-2-1.2-.5-1.700 1.200-1.7-1.7L3 11.2 2.500 10l-2-.4V7.200l2-.4L3 5.700 1.800 4l1.7-1.700 1.700 1.2L6.400 3zM8 5.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5z" fill-rule="evenodd"/>'),
  left: svg('<path d="M10.500 1.500 4 8l6.500 6.500 1.500-1.500-5-5 5-5z"/>'),
  right: svg('<path d="M5.500 1.500 12 8l-6.500 6.500L4 13l5-5-5-5z"/>')
};

// ---- header and sidebar ----
function shell() {
  if (!on()) {
    document.querySelectorAll('.c-logo,.c-set,#cguide').forEach(e => e.remove());
    body.classList.remove('c-nog', 'c-watch');
    return;
  }
  if (!document.querySelector('.c-logo')) {
    document.querySelector('header .brand').insertAdjacentHTML('beforeend', '<a class="c-logo" href="#" data-c="nav" aria-label="DashTube home">Dash<b>Tube</b></a>');
    document.querySelector('header .capw').parentNode.insertAdjacentHTML('beforeend', `<a class="c-set" href="#settings" aria-label="Settings">${ICON.settings}<span>Settings</span></a>`);
  }
  if (!document.getElementById('cguide')) document.querySelector('.wrap').insertAdjacentHTML('afterbegin', '<nav id="cguide" class="c-guide" aria-label="Guide"></nav>');
  guide();
}
const row = (k, href, icon, label) => `<a class="c-nv" data-c="nav" data-k="${esc(k)}" href="${href}">${icon}<span>${label}</span></a>`;
let navKey = null;
function guide() {
  const el = document.getElementById('cguide'); if (!el) return;
  const subs = (DT.subs || []).map(cid => [cid, chName(cid)]).filter(s => s[1]).sort((a, b) => a[1].localeCompare(b[1]));
  const y = el.scrollTop;
  el.innerHTML = row('home', '#', ICON.home, 'What to Watch') + '<hr>'
    + '<h3>Best of DashTube</h3>' + (DT.CATS || []).map(c => row(c[0], '#' + c[0], ICON[c[0]] || ICON.more, esc(c[1]))).join('') + '<hr>'
    + row('later', '#later', ICON.later, 'Watch later') + row('history', '#history', ICON.history, 'History') + row('subs', '#subs', ICON.subs, 'Subscriptions') + '<hr>'
    + (subs.length ? subs.map(([cid, ch]) => row('c-' + DT.enc(cid), hrefC(cid), DT.avHTML(cid, ch, 18), esc(ch))).join('')
      : '<p class="c-hint">Subscribe to channels to see them here. Your list is saved in this browser.</p>')
    + '<hr>' + row('settings', '#settings', ICON.settings, 'Settings');
  el.scrollTop = y;
  mark();
}
function mark() {
  const k = navKey === 'all' ? 'home' : navKey;
  document.querySelectorAll('#cguide .c-nv').forEach(a => {
    const m = !!k && a.dataset.k === k;
    a.classList.toggle('c-act', m);
    m ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  });
}
function nav(key) {
  if (!on()) return;
  navKey = key;
  body.classList.toggle('c-watch', DT.view === 'watch');
  mark();
  initRows();
}
function menu() {
  if (body.classList.contains('c-watch') || innerWidth <= 1000) {
    if (body.classList.toggle('dr')) { const a = document.querySelector('#cguide .c-nv'); if (a) a.focus({preventScroll: true}); }
  } else body.classList.toggle('c-nog');
  initRows();
}

// ---- shared pieces ----
const thumb = v => `<a class="c-th" href="${hrefW(v)}" tabindex="-1" aria-hidden="true">${DT.thumbHTML(v)}<span class="c-dur">${DT.fmtDur(v.len)}</span></a>`;
const info = v => `<a class="c-t" href="${hrefW(v)}" title="${esc(v.t)}">${esc(v.t)}</a><div class="c-by">by <a href="${hrefC(v.cid)}">${esc(v.ch)}</a></div><div class="c-m"><span>${DT.fmtN(v.views)} view${v.views === 1 ? '' : 's'}</span><span>${esc(DT.relAge(v))}</span></div>`;
const card = v => `<div class="c-v">${thumb(v)}${info(v)}</div>`;
const item = v => `<div class="c-li">${thumb(v)}<div>${info(v)}</div></div>`;
const unfreeze = () => DT.win.kind === 'all' ? '' : '<button type="button" class="pill" data-act="tmreset">Unfreeze</button>';
const empty = (big, small, more = '') => `<div class="c-empty"><p class="c-big">${esc(big)}</p><p>${esc(small)}</p>${more}</div>`;
const tabs = all => `<nav class="c-tabs" aria-label="Home"><a href="#" data-c="nav"${all ? '' : ' class="c-act" aria-current="page"'}>What to Watch</a><a href="#all" data-c="nav"${all ? ' class="c-act" aria-current="page"' : ''}>All videos</a></nav>`;
const page = (inner, top = '') => `<div class="c-page">${top}<div class="c-col">${inner}</div></div>`;
function years() {
  const ys = [...new Set(DT.W.map(v => v.day.slice(0, 4)))].sort(), cur = DT.year;
  const chip = (y, label) => `<button type="button" class="c-chip${cur === y ? ' c-act' : ''}" data-year="${y}" aria-pressed="${cur === y}">${label}</button>`;
  return `<div class="c-years" role="group" aria-label="Upload year">${chip('all', 'Any year')}${ys.map(y => chip(y, y)).join('')}</div>`;
}
const filters = extra => `<div class="c-filters">${years()}<div class="c-sels">${extra || ''}${DT.updSel()}${DT.sortSel()}</div></div>`;

// ---- home: featured block and channel rows ----
function featured(W) {
  const from = addDays(DT.HI, -30), pick = W.filter(v => v.day >= from).slice(0, 4);
  for (let i = 0; pick.length < 4 && i < W.length; i++) if (!pick.includes(W[i])) pick.push(W[i]);
  const [lead, ...side] = pick;
  return `<section class="c-feat${side.length ? '' : ' c-solo'}" aria-label="Featured videos"><div class="c-lead">${thumb(lead)}<div>${info(lead)}</div></div>${side.length ? `<div class="c-side">${side.map(item).join('')}</div>` : ''}</section>`;
}
// Channels by total views in the range: those with 6+ videos first; if fewer than a screenful, those with 3 to 5 follow.
function rank(W) {
  if (rowsFor === W) return ranked;
  const M = new Map();
  for (const v of W) { let c = M.get(v.cid); if (!c) M.set(v.cid, c = {cid: v.cid, ch: v.ch, views: 0, L: []}); c.views += v.views; c.L.push(v); }
  const by = (a, b) => b.views - a.views, all = [...M.values()];
  let top = all.filter(c => c.L.length >= 6).sort(by);
  if (top.length < ROWS) top = top.concat(all.filter(c => c.L.length >= 3 && c.L.length < 6).sort(by));
  rowsFor = W; rowsShown = ROWS;
  return ranked = top;
}
const strip = (L, label) => `<div class="c-sw"><button type="button" class="c-arr c-prev" data-c="prev" aria-label="Previous videos: ${esc(label)}" hidden>${ICON.left}</button><div class="c-strip">${L.map(card).join('')}</div><button type="button" class="c-arr c-next" data-c="next" aria-label="More videos: ${esc(label)}" hidden>${ICON.right}</button></div>`;
const chanRow = c => `<section class="c-row"><div class="c-rh"><a class="c-av" href="${hrefC(c.cid)}" tabindex="-1" aria-hidden="true">${DT.avHTML(c.cid, c.ch, 20)}</a><h2><a href="${hrefC(c.cid)}">${esc(c.ch)}</a></h2><span class="c-note">Recommended channel</span>${subBtn(c.cid, 'row')}</div>${strip(c.L.slice().sort((a, b) => b.views - a.views).slice(0, PER_ROW), c.ch)}</section>`;
const moreRows = () => rowsShown < ranked.length ? '<div class="c-more"><button type="button" class="pill" data-c="rows">Load more</button></div>' : '';
function front() {
  const W = DT.W, i = DT.winInfo();
  if (!W.length) return page(`<div class="c-box">${empty('No videos in this range.', `Nothing was uploaded in the range you froze on (${i.pre}${i.label}).`, unfreeze() + '<button type="button" class="pill" data-act="tm">Open the time machine</button>')}</div>`, tabs(false));
  const top = rank(W);
  let rows;
  if (top.length) rows = `<div class="c-rows">${top.slice(0, rowsShown).map(chanRow).join('')}</div>${moreRows()}`;
  // Very small ranges: no channel has 3 videos, so one row of whatever the featured block did not take.
  else rows = W.length > 4 ? `<section class="c-row"><div class="c-rh"><h2>More from this range</h2></div>${strip(W.slice(4, 4 + PER_ROW), 'from this range')}</section>` : '';
  return page(`<div class="c-box"><h1 class="sr">What to Watch</h1>${featured(W)}${rows}</div>`, tabs(false));
}
function home({cat, all, L}) {
  const q = DT.q;
  if (!cat && !q && !all) return front();
  const c = cat && DT.CAT[cat], none = () => empty(DT.win.kind === 'all' ? 'Nothing from before Jan 16, 2017 matches.' : 'Nothing in the range you froze on matches.', 'Try another word, a different year or a different shelf.', unfreeze());
  if (q) {
    const head = `<div class="c-ph"><h1>About ${DT.plural(L.length, 'result')}</h1><p>for “${esc(q)}”${c ? ' in ' + esc(c[1]) : ''}</p></div>`;
    return page(`<div class="c-box">${head}${filters('<button type="button" class="pill" data-act="clear">Clear search</button>')}${L.length ? DT.gridHTML(L, item, 'c-results') : none()}</div>`);
  }
  const head = `<div class="c-ph"><h1>${c ? esc(c[1]) : 'All videos'}</h1><p>${c ? esc(c[2]) + ' ' : ''}${DT.plural(L.length, 'video')}${DT.year === 'all' ? '' : ' from ' + esc(DT.year)}.</p></div>`;
  return page(`<div class="c-box">${head}${filters()}${L.length ? DT.gridHTML(L, card, 'c-grid') : none()}</div>`, c ? '' : tabs(true));
}

// ---- channel ----
function channel({cid, ch, all, L}) {
  const total = Array.isArray(all) ? all.length : L.length, views = L.reduce((a, v) => a + v.views, 0);
  const count = DT.win.kind === 'all' ? `${DT.plural(L.length, 'video')} in this archive` : `${DT.fmtN(L.length)} of its ${DT.plural(total, 'video')} here are in the frozen range`;
  const head = `<div class="c-chan">${DT.avHTML(cid, ch, 100)}<div class="c-chi"><h1>${esc(ch)}</h1><p>${count} • ${DT.fmtV(views)} views between them</p><p><a href="${DT.chUrl(cid)}" target="_blank" rel="noopener">Channel on YouTube</a></p></div>${subBtn(cid, 'channel')}</div>`;
  const bar = `<div class="c-filters"><h2>Videos</h2><div class="c-sels">${DT.sortSel()}</div></div>`;
  return page(`<div class="c-box">${head}${bar}${L.length ? DT.gridHTML(L, card, 'c-grid') : empty('None of this channel’s videos are in the range you froze on.', 'Change the frozen range to see them.', unfreeze())}</div>`);
}

// ---- Watch later, History, Subscriptions ----
function list({kind, title, sub, all, L, hidden, none}) {
  const n = Array.isArray(all) ? all.length : L.length;
  const clear = kind === 'history' && n ? '<button type="button" class="pill" data-act="clearhist">Clear all watch history</button>' : '';
  const out = hidden && L.length ? `<p class="c-out">${DT.plural(hidden, 'more video')} ${hidden === 1 ? 'is' : 'are'} outside the range you froze on. ${unfreeze()}</p>` : '';
  const head = `<div class="c-ph c-split"><div><h1>${esc(title)}</h1><p>${esc(sub || '')}</p></div>${clear}</div>${out}`;
  const big = none && none[0] || 'Nothing here yet.', small = none && none[1] || '';
  const content = !L.length ? empty(big, small, n ? unfreeze() : '') : kind === 'subs' ? DT.gridHTML(L, card, 'c-grid') : DT.gridHTML(L, item, 'c-results');
  return page(`<div class="c-box">${head}${content}</div>`);
}

// ---- subscribe button: one element, so it can be swapped in place ----
function subBtn(cid, variant = 'row') {
  const sub = (DT.subs || []).includes(cid), n = DT.subsOf(cid), name = chName(cid) || 'this channel';
  const label = sub ? `Unsubscribe from ${name}` : `Subscribe to ${name}${n == null ? '' : `, ${DT.fmtN(n)} subscribers`}`;
  const inner = sub
    ? `<span class="c-sb">${svg('<path class="c-s1" d="M2 8.500 3.800 6.700 6.300 9.200 12.200 3.300 14 5.100 6.300 12.800z"/><path class="c-s2" d="M3 6.500h10v3H3z"/>', 12)}<span class="c-s1">Subscribed</span><span class="c-s2">Unsubscribe</span></span>`
    : `<span class="c-sb"><i class="c-play"></i>Subscribe</span>${n == null ? '' : `<span class="c-cnt">${DT.fmtN(n)}</span>`}`;
  return `<button type="button" class="c-sub${sub ? ' c-on' : ''}" data-act="sub" data-cid="${esc(cid)}" data-v="${esc(variant)}" aria-label="${esc(label)}">${inner}</button>`;
}

// ---- row paging ----
function arrows(sw) {
  const s = sw.querySelector('.c-strip'), prev = sw.querySelector('.c-prev'), next = sw.querySelector('.c-next');
  const a = s.scrollLeft < 4, z = s.scrollLeft + s.clientWidth > s.scrollWidth - 4;
  // keep the keyboard on the row when the arrow it was on goes away
  if (a && document.activeElement === prev && !z) { next.hidden = false; next.focus({preventScroll: true}); }
  if (z && document.activeElement === next && !a) { prev.hidden = false; prev.focus({preventScroll: true}); }
  prev.hidden = a; next.hidden = z;
}
function initRows() { document.querySelectorAll('.c-sw').forEach(arrows); }
document.addEventListener('scroll', e => { const s = e.target; if (s.classList && s.classList.contains('c-strip')) arrows(s.parentNode); }, true);
let raf = 0;
addEventListener('resize', () => {
  if (!on() || raf) return;
  raf = requestAnimationFrame(() => { raf = 0; if (innerWidth > 1000 && !body.classList.contains('c-watch')) body.classList.remove('dr'); initRows(); });
});

document.addEventListener('click', e => {
  if (!on()) return;
  const t = e.target.closest('[data-c]'); if (!t) return;
  const c = t.dataset.c;
  if (c === 'nav') {
    body.classList.remove('dr');
    if (DT.q && !e.ctrlKey && !e.metaKey && !e.shiftKey) {   // leaving a search: drop the query without routing, so the link adds the only history entry
      DT.clearSearch();
      if (t.getAttribute('href') === (location.hash || '#')) { e.preventDefault(); DT.route(); scrollTo(0, 0); }
    }
  }
  else if (c === 'prev' || c === 'next') {
    const st = t.parentNode.querySelector('.c-strip');
    st.scrollBy({left: (st.clientWidth + 10) * (c === 'next' ? 1 : -1), behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth'});
  }
  else if (c === 'rows') {
    const box = document.querySelector('.c-rows'), from = rowsShown; if (!box) return;
    rowsShown += ROWS;
    box.insertAdjacentHTML('beforeend', ranked.slice(from, rowsShown).map(chanRow).join(''));
    const first = box.children[from];
    t.parentNode.outerHTML = moreRows();
    if (first) first.querySelector('h2 a').focus({preventScroll: true});
    initRows();
  }
});

// Escape closes the drawer (index.html drops body.dr); the keyboard goes back to the button that opens it.
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape' || !on() || !(body.classList.contains('c-watch') || innerWidth <= 1000) || !document.activeElement?.closest('#cguide')) return;
  body.classList.remove('dr');
  document.querySelector('header [data-act=menu]')?.focus();
});

DT.classic = Object.assign(DT.classic || {}, {shell, guide, nav, menu, home, channel, list, subBtn});
}
