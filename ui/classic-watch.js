// 2015 watch page: DT.classic.watch / afterWatch / laterBtn. Comments inside #cm are rendered by index.html.
{
const DT = window.DT;
const icon = (d, size = 20) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false">${d}</svg>`;
const PLUS = '<path d="M10.5 3h3v7.5H21v3h-7.5V21h-3v-7.5H3v-3h7.5z"/>';
const CHECK = '<path d="M9 16.2 4.8 12l-1.9 1.9L9 20 21.1 7.9 19.2 6z"/>';
const SHARE = '<circle cx="18" cy="5" r="3.2"/><circle cx="6" cy="12" r="3.2"/><circle cx="18" cy="19" r="3.2"/><path d="M6 12l12-7M6 12l12 7" stroke="currentColor" stroke-width="2.2"/>';
const DOTS = '<circle cx="4" cy="12" r="2.4"/><circle cx="12" cy="12" r="2.4"/><circle cx="20" cy="12" r="2.4"/>';
const THUMB = '<path d="M1 21h4V9H1v12zm22-11c0-1.1-.9-2-2-2h-6.31l.95-4.57.03-.32c0-.41-.17-.79-.44-1.06L14.17 1 7.59 7.59C7.22 7.95 7 8.45 7 9v10c0 1.1.9 2 2 2h9c.83 0 1.54-.5 1.84-1.22l3.02-7.05c.09-.23.14-.47.14-.73v-2z"/>';
const count = n => Number.isSafeInteger(n) && n >= 0 ? n : null;

function laterBtn(id) {
  const on = DT.later.includes(id);
  return `<button type="button" class="cw-act cw-later" data-act="later" data-id="${DT.esc(id)}" aria-pressed="${on}" aria-label="Add to Watch later" title="${on ? 'Remove from Watch later' : 'Add to Watch later'}">${icon(on ? CHECK : PLUS)}<span>${on ? 'Added' : 'Add to'}</span></button>`;
}

function item(v) {
  return `<li><a class="cw-item" href="#w-${DT.enc(v.id)}"><span class="cw-th">${DT.thumbHTML(v)}<span class="cw-dur">${DT.fmtDur(v.len)}</span></span><span class="cw-info"><span class="cw-it">${DT.esc(v.t)}</span><span class="cw-im">by ${DT.esc(v.ch)}</span><span class="cw-im">${DT.plural(v.views, 'view')}</span></span></a></li>`;
}

function moreMenu(v) {
  const up = DT.UPD[v.era], cat = DT.CAT[v.cat], ver = v.era ? up[0] : 'Before 1.0';
  const row = (k, x) => `<div class="cw-mrow"><span>${k}</span><span>${x}</span></div>`;
  return `<div class="cw-menu" id="cw-menu" hidden><a href="${DT.esc(DT.ytUrl(v.id))}" target="_blank" rel="noopener">Open on YouTube</a><a href="${DT.esc(DT.chUrl(v.cid))}" target="_blank" rel="noopener">Channel on YouTube</a>`
    + row('Game version then', `<button type="button" class="lnk" data-upd="${DT.esc(up[0])}" title="Show everything from ${v.era ? 'update ' + DT.esc(up[0]) : 'before 1.0'}">${DT.esc(ver)}</button>`)
    + row('Length', DT.fmtDur(v.len)) + row('Upload time', DT.esc(DT.fmtTime(v.pub)))
    + row('Shelf', `<a href="#${DT.esc(cat[0])}">${DT.esc(cat[1])}</a>`) + '</div>';
}

function watch({v, nx, out}) {
  const ch = DT.esc(v.ch), chan = '#c-' + DT.enc(v.cid);
  const thumb = (cls, label, extra = '') => `<span class="cw-vote ${cls}" role="img" aria-label="${label}">${icon(THUMB, 19)}<span class="cw-n"></span>${extra}</span>`;
  return `<div class="cw-watch" data-id="${DT.esc(v.id)}">
<div class="cw-main">
<div class="cw-player">${DT.playerHTML(v)}</div>
${out || ''}
<section class="cw-card cw-head">
<h1 class="cw-title">${DT.esc(v.t)}</h1>
<div class="cw-owner"><a class="cw-av" href="${chan}" aria-label="${ch}" tabindex="-1">${DT.avHTML(v.cid, v.ch, 48)}</a><div class="cw-who"><a class="cw-ch" href="${chan}">${ch}</a><div class="cw-sub">${DT.classic.subBtn ? DT.classic.subBtn(v.cid) : ''}</div></div>
<div class="cw-stats"><div class="cw-views">${DT.fmtN(v.views)}<span class="sr"> views</span></div><div class="cw-bar"><i></i></div></div></div>
<div class="cw-acts">${laterBtn(v.id)}<button type="button" class="cw-act" data-act="copy" data-url="${DT.esc(DT.ytUrl(v.id))}" title="Copy the YouTube link">${icon(SHARE, 18)}<span>Share</span></button>
<div class="cw-more"><button type="button" class="cw-act cw-moreb" aria-expanded="false" aria-controls="cw-menu">${icon(DOTS)}<span>More</span></button>${moreMenu(v)}</div>
<div class="cw-votes"><a class="cw-credit" href="https://returnyoutubedislike.com/" target="_blank" rel="noopener" title="Dislike counts are estimates from Return YouTube Dislike" hidden>Dislikes: Return YouTube Dislike</a>${thumb('cw-like', 'Likes')}${thumb('cw-dis', 'Dislikes')}</div></div>
</section>
<section class="cw-card cw-desc">
<p class="cw-pub">Published on ${DT.fmtDate(v.pub)}</p>
<div class="cw-text" id="cw-text"><span class="cw-mut">Loading description…</span></div>
<button type="button" class="cw-toggle" aria-expanded="false" aria-controls="cw-text" hidden>Show more</button>
</section>
<section class="cm" id="cm" aria-live="polite"></section>
</div>
<aside class="cw-card cw-rail" aria-label="Up Next">
<div class="cw-rh"><h2>Up Next</h2><span class="cw-ap" aria-hidden="true">Autoplay</span><span class="cw-i" title="When autoplay is on, the first video in Up Next starts after this one ends." aria-hidden="true">i</span><button type="button" class="cw-switch" data-act="autoplay" role="switch" aria-checked="${!!DT.settings.autoplay}" aria-label="Autoplay">${icon(CHECK, 11)}</button></div>
${nx.length ? `<ul class="cw-list">${nx.map(item).join('')}</ul>` : '<p class="cw-none">Nothing else in the range you froze on.</p>'}
</aside>
</div>`;
}

// ---- description: everything escaped; only http(s) URLs become links ----
function linkify(text) {
  const re = /https?:\/\/[^\s<>"'`，。、！？（）「」『』【】《》]+/gi;
  let h = '', at = 0, m;
  while ((m = re.exec(text))) {
    let u = m[0];
    // Punctuation that ends the sentence, not the address. A closing bracket stays if it has its opener inside the URL.
    for (;;) {
      const c = u[u.length - 1], open = {')': '(', ']': '[', '}': '{'}[c];
      if ('.,;:!?*~|…'.includes(c) || (open && u.split(open).length < u.split(c).length)) u = u.slice(0, -1); else break;
    }
    try { new URL(u); } catch (e) { continue; }
    h += DT.esc(text.slice(at, m.index)) + `<a href="${DT.esc(u)}" target="_blank" rel="noopener nofollow">${DT.esc(u)}</a>`;
    at = m.index + u.length;
  }
  return h + DT.esc(text.slice(at));
}
function fitDesc(root) {
  const text = root.querySelector('.cw-text'), btn = root.querySelector('.cw-toggle'), card = root.querySelector('.cw-desc');
  const open = card.classList.contains('cw-open');
  btn.hidden = !open && text.scrollHeight <= text.clientHeight + 1;
}
let sizer;
function showDesc(root, x) {
  const desc = x && typeof x.desc === 'string' ? x.desc.replace(/\r\n?/g, '\n').trim() : null;
  root.querySelector('.cw-text').innerHTML = desc ? linkify(desc) : `<span class="cw-mut">${desc === '' ? 'No description has been added to this video.' : 'The description isn’t available.'}</span>`;
  sizer?.disconnect();
  if (window.ResizeObserver) { sizer = new ResizeObserver(() => fitDesc(root)); sizer.observe(root.querySelector('.cw-text')); }
  fitDesc(root);
  document.fonts?.ready.then(() => { if (root.isConnected) fitDesc(root); });
}

// ---- dislikes: estimates from Return YouTube Dislike, kept in memory, never retried while rate-limited ----
const RYD = new Map();
let rydWait = 0;
function ryd(id) {
  if (RYD.has(id)) return RYD.get(id);
  if (Date.now() < rydWait) return Promise.resolve(null);
  const p = (async () => {
    try {
      const r = await fetch('https://returnyoutubedislikeapi.com/votes?videoId=' + encodeURIComponent(id), {signal: AbortSignal.timeout(8000)});
      if (r.status === 429) {
        const ra = r.headers.get('Retry-After'), s = Number(ra) || (Date.parse(ra) - Date.now()) / 1000;
        rydWait = Date.now() + (s > 0 ? s : 60) * 1000;
      }
      if (!r.ok) { if (r.status !== 400 && r.status !== 404) RYD.delete(id); return null; }
      const j = await r.json();
      return {likes: count(j.likes), dislikes: count(j.dislikes)};
    } catch (e) { RYD.delete(id); return null; }
  })();
  RYD.set(id, p);
  return p;
}

function showVotes(root, likes, dislikes) {
  const set = (cls, n, label, title) => {
    const el = root.querySelector(cls);
    el.querySelector('.cw-n').textContent = n === null ? '' : DT.fmtN(n);
    el.setAttribute('aria-label', n === null ? label + ': count not available' : title);
    if (n === null) el.removeAttribute('title'); else el.title = title;
  };
  set('.cw-like', likes, 'Likes', likes === null ? '' : DT.plural(likes, 'like'));
  set('.cw-dis', dislikes, 'Dislikes', dislikes === null ? '' : `About ${DT.plural(dislikes, 'dislike')} (an estimate from Return YouTube Dislike)`);
  root.querySelector('.cw-credit').hidden = dislikes === null;
  const bar = root.querySelector('.cw-bar'), ok = likes !== null && dislikes !== null && likes + dislikes > 0;
  bar.classList.toggle('cw-on', ok);
  if (ok) { bar.firstChild.style.width = (likes / (likes + dislikes) * 100).toFixed(2) + '%'; bar.title = `${DT.fmtN(likes)} likes, about ${DT.fmtN(dislikes)} dislikes (estimate)`; }
}

// Late replies are dropped: each call writes only into the page it was started for, and only while that page is up.
function afterWatch(v) {
  const root = document.querySelector('.cw-watch');
  if (!root || root.dataset.id !== v.id) return;
  const here = () => root.isConnected && root.dataset.id === v.id;
  let x, r;                                   // undefined until that reply is in
  const votes = () => showVotes(root, count(x?.likes) ?? r?.likes ?? null, r?.dislikes ?? null);
  DT.extra(v.id).then(d => { x = d; if (here()) { showDesc(root, d); votes(); } });
  ryd(v.id).then(d => { r = d; if (here()) votes(); });
}

// ---- More menu and SHOW MORE (every data-act control is handled by index.html) ----
function closeMenu(refocus) {
  const m = document.getElementById('cw-menu'); if (!m || m.hidden) return;
  const b = document.querySelector('.cw-moreb');
  m.hidden = true; b.setAttribute('aria-expanded', 'false');
  if (refocus) b.focus();
}
function setOpen(card, open) {
  const b = card.querySelector('.cw-toggle');
  card.classList.toggle('cw-open', open); b.setAttribute('aria-expanded', open); b.textContent = open ? 'Show less' : 'Show more';
  if (!open) card.querySelector('.cw-text').scrollTop = 0;
}
document.addEventListener('click', e => {
  const t = e.target;
  const mb = t.closest('.cw-moreb');
  if (mb) {
    const m = document.getElementById('cw-menu'), open = m.hidden;
    m.hidden = !open; mb.setAttribute('aria-expanded', open);
    return;
  }
  if (!t.closest('.cw-menu') || t.closest('a, [data-upd]')) closeMenu(false);
  const more = t.closest('.cw-toggle');
  if (more) { const card = more.closest('.cw-desc'); setOpen(card, !card.classList.contains('cw-open')); fitDesc(card.closest('.cw-watch')); return; }
  // index.html swaps the Add to button for a new one; keep keyboard focus on it.
  if (!t.isConnected && t.closest('.cw-later') && document.activeElement === document.body) document.querySelector('.cw-acts .cw-later')?.focus();
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMenu(true); });
// Tabbing to a link hidden in the collapsed description opens it.
document.addEventListener('focusin', e => {
  const text = e.target.closest?.('.cw-text'); if (!text || e.target === text) return;
  const card = text.closest('.cw-desc');
  if (!card.classList.contains('cw-open') && e.target.offsetTop >= text.clientHeight) setOpen(card, true);
});

DT.classic = Object.assign(DT.classic || {}, {watch, afterWatch, laterBtn});
}
