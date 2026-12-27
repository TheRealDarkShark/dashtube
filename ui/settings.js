// Settings page (#settings): DT.settingsPage() returns its HTML for both looks.
// Its own delegated listeners handle the controls marked with data-set, data-clear, data-st and the key form.
(function () {
  'use strict';

  const DEFAULTS = {ui: 'modern', theme: 'system', cmOrder: 'relevance', cmOld: true, autoplay: false};
  const LISTS = {
    hist: {
      ask: n => `Clear your watch history? This removes ${pl(n, 'video')} from this browser. It cannot be undone.`,
      done: 'History cleared.'
    },
    later: {
      ask: n => `Empty Watch later? This removes ${pl(n, 'video')} saved in this browser. It cannot be undone.`,
      done: 'Watch later emptied.'
    },
    subs: {
      ask: n => `Remove all ${pl(n, 'subscription')}? This removes them from this browser. It cannot be undone.`,
      done: 'Subscriptions removed.'
    }
  };
  const RESET_ASK = 'Reset all settings to the defaults? Layout, theme, comments and autoplay go back to their defaults. Your history, Watch later, subscriptions and API key are kept.';
  const KEY_REMOVE_ASK = 'Remove the YouTube API key from this browser? Comments will not load until you add a key again.';
  const CHANGED = {
    ui: s => s.ui === '2015' ? 'Layout: 2015 YouTube' : 'Layout: Modern',
    theme: s => 'Theme: ' + ({system: 'System', light: 'Light', dark: 'Dark'})[s.theme],
    cmOrder: s => 'Comments sorted: ' + ({relevance: 'Most relevant', newest: 'Newest', oldest: 'Oldest'})[s.cmOrder],
    cmOld: s => s.cmOld ? 'Comments: only from the period or earlier' : 'Comments: later comments shown too',
    autoplay: s => s.autoplay ? 'Autoplay on' : 'Autoplay off'
  };

  // Art: simple sketches of each layout. Colours come from classes, so both themes work.
  const ART_MODERN = `<svg class="st-art" viewBox="0 0 240 136" aria-hidden="true" focusable="false">
<rect class="st-f" x="14" y="12" width="92" height="10" rx="5"/>
<rect class="st-f" x="192" y="11" width="34" height="12" rx="6"/>
<rect class="st-f" x="14" y="34" width="64" height="36" rx="6"/>
<rect class="st-f" x="88" y="34" width="64" height="36" rx="6"/>
<rect class="st-f" x="162" y="34" width="64" height="36" rx="6"/>
<path class="st-s" d="M14 78h46M14 88h30M88 78h44M88 88h28M162 78h50M162 88h34"/>
<rect class="st-f" x="14" y="106" width="64" height="20" rx="6"/>
<rect class="st-f" x="88" y="106" width="64" height="20" rx="6"/>
<rect class="st-f" x="162" y="106" width="64" height="20" rx="6"/>
</svg>`;
  const ART_2015 = `<svg class="st-art" viewBox="0 0 240 136" aria-hidden="true" focusable="false">
<path class="st-s" d="M0 20h240"/>
<rect class="st-r" x="8" y="6" width="14" height="8" rx="2"/>
<rect class="st-f" x="80" y="5" width="112" height="9" rx="2"/>
<path class="st-s" d="M8 30h28M8 40h28M8 50h28M8 60h28"/>
<rect class="st-f" x="50" y="26" width="110" height="62" rx="4"/>
<rect class="st-f" x="168" y="26" width="64" height="18" rx="3"/>
<rect class="st-f" x="168" y="48" width="64" height="18" rx="3"/>
<rect class="st-f" x="168" y="70" width="64" height="18" rx="3"/>
<rect class="st-f" x="50" y="100" width="40" height="24" rx="3"/>
<rect class="st-f" x="98" y="100" width="40" height="24" rx="3"/>
<rect class="st-f" x="146" y="100" width="40" height="24" rx="3"/>
<rect class="st-f" x="194" y="100" width="40" height="24" rx="3"/>
</svg>`;

  const pl = (n, word) => `${n} ${n === 1 ? word : word + 's'}`;
  const NOUN = {hist: 'video', later: 'video', subs: 'channel'};
  const S = () => Object.assign({}, DEFAULTS, window.DT && window.DT.settings);
  const hasKey = () => !!(window.DT && window.DT.hasKey);
  const count = w => {
    const a = window.DT && window.DT[w];
    return Array.isArray(a) ? a.length : 0;
  };

  function radioOpt(name, set, value, text, checked, disabled, fid) {
    return `<label class="st-opt"><input type="radio" name="${name}" value="${value}" data-set="${set}" data-fid="${fid}"${checked ? ' checked' : ''}${disabled ? ' disabled' : ''}><span>${text}</span></label>`;
  }

  function layoutCard(value, title, desc, art, checked) {
    return `<label class="st-card"><span class="st-card-head"><input type="radio" name="st-ui" value="${value}" data-set="ui" data-fid="ui-${value}"${checked ? ' checked' : ''}><span>${title}</span></span>${art}<span class="st-card-desc">${desc}</span></label>`;
  }

  function keyHTML() {
    if (hasKey()) {
      return `<div data-st-key data-state="saved"><p class="st-label">YouTube API key</p><p class="st-help">A YouTube API key is saved in this browser.</p><div class="st-actions"><button type="button" class="st-btn" data-st="removekey" data-fid="key-remove">Remove key</button></div></div>`;
    }
    return `<div data-st-key data-state="empty"><form class="st-keyform" data-st-form="key" autocomplete="off"><label class="st-label" for="st-key">YouTube API key</label><div class="st-keyline"><input id="st-key" class="st-keyin" type="password" autocomplete="off" spellcheck="false" aria-describedby="st-key-help" data-fid="key-input"><button type="submit" class="st-btn st-primary" data-fid="key-save">Save key</button></div><p class="st-help" id="st-key-help">Stored in this browser only. Sent only to Google.</p></form></div>`;
  }

  function countRow(w, label, button, help, fid) {
    return `<div class="st-row"><div class="st-row-main"><span class="st-row-label" id="st-l-${w}">${label}</span><p class="st-help">${help} <span data-count="${w}">${pl(count(w), NOUN[w])}</span></p></div><button type="button" class="st-btn" data-clear="${w}" data-fid="${fid}" aria-describedby="st-l-${w}"${count(w) ? '' : ' disabled'}>${button}</button></div>`;
  }

  function settingsPage() {
    const s = S(), on2015 = s.ui === '2015';
    return `<div class="st" id="st-page">
<h1 class="st-title">Settings</h1>

<section class="st-sec" aria-labelledby="st-h-layout">
<h2 id="st-h-layout" tabindex="-1" data-fid="h-layout">Layout</h2>
<fieldset class="st-fs"><legend class="st-sr">Layout</legend>
<div class="st-cards">
${layoutCard('modern', 'Modern', 'Videos in a grid, with a side menu. The default.', ART_MODERN, !on2015)}
${layoutCard('2015', '2015 YouTube', 'How the site looked in 2015. Always light.', ART_2015, on2015)}
</div>
</fieldset>
</section>

<section class="st-sec" aria-labelledby="st-h-theme">
<h2 id="st-h-theme" tabindex="-1" data-fid="h-theme">Theme</h2>
<fieldset class="st-fs"><legend class="st-sr">Theme</legend>
<div class="st-opts">
${radioOpt('st-theme', 'theme', 'system', 'System', s.theme === 'system', on2015, 'theme-system')}
${radioOpt('st-theme', 'theme', 'light', 'Light', s.theme === 'light', on2015, 'theme-light')}
${radioOpt('st-theme', 'theme', 'dark', 'Dark', s.theme === 'dark', on2015, 'theme-dark')}
</div>
</fieldset>
<p class="st-help" data-note="2015"${on2015 ? '' : ' hidden'}>The 2015 look is always light.</p>
</section>

<section class="st-sec" aria-labelledby="st-h-comments">
<h2 id="st-h-comments" tabindex="-1" data-fid="h-comments">Comments</h2>
<fieldset class="st-fs"><legend class="st-label">Default sort</legend>
<div class="st-opts">
${radioOpt('st-cmorder', 'cmOrder', 'relevance', 'Most relevant', s.cmOrder === 'relevance', false, 'cmorder-relevance')}
${radioOpt('st-cmorder', 'cmOrder', 'newest', 'Newest', s.cmOrder === 'newest', false, 'cmorder-newest')}
${radioOpt('st-cmorder', 'cmOrder', 'oldest', 'Oldest', s.cmOrder === 'oldest', false, 'cmorder-oldest')}
</div>
<p class="st-help">Newest and Oldest may need many reads on very popular videos. Each read of 100 comments uses 1 of the key’s 10,000 daily units.</p>
</fieldset>
<div class="st-row">
<div class="st-row-main"><label class="st-row-label" for="st-cmold">Only show comments from the selected period or earlier</label><p class="st-help">On by default. Off also shows comments posted after the selected period.</p></div>
<input id="st-cmold" class="st-switch" type="checkbox" role="switch" data-set="cmOld" data-fid="cmold"${s.cmOld ? ' checked' : ''}>
</div>
<div class="st-row st-row-key">
<div class="st-row-main"><div data-st-key-wrap>${keyHTML()}</div></div>
</div>
</section>

<section class="st-sec" aria-labelledby="st-h-playback">
<h2 id="st-h-playback" tabindex="-1" data-fid="h-playback">Playback</h2>
<div class="st-row">
<div class="st-row-main"><label class="st-row-label" for="st-autoplay">Autoplay</label><p class="st-help">When a video ends, the first Up Next video plays.</p></div>
<input id="st-autoplay" class="st-switch" type="checkbox" role="switch" data-set="autoplay" data-fid="autoplay"${s.autoplay ? ' checked' : ''}>
</div>
</section>

<section class="st-sec" aria-labelledby="st-h-data">
<h2 id="st-h-data" tabindex="-1" data-fid="h-data">Your data</h2>
<p class="st-help">Everything is stored only in this browser.</p>
${countRow('hist', 'History', 'Clear history', 'Videos you opened.', 'clear-hist')}
${countRow('later', 'Watch later', 'Clear Watch later', 'Videos you saved.', 'clear-later')}
${countRow('subs', 'Subscriptions', 'Clear subscriptions', 'Channels you subscribed to.', 'clear-subs')}
<div class="st-row">
<div class="st-row-main"><span class="st-row-label" id="st-l-reset">Reset all settings</span><p class="st-help">Layout, theme, comments and autoplay go back to their defaults. Lists and the API key are kept.</p></div>
<button type="button" class="st-btn" data-st="reset" data-fid="reset" aria-describedby="st-l-reset">Reset all settings</button>
</div>
</section>
</div>`;
  }

  // Keeps the window scroll position across an action that may re-render the page.
  function keep(fn) {
    const y = window.scrollY;
    fn();
    if (window.scrollY !== y) window.scrollTo(0, y);
  }

  // Puts keyboard focus back on a control by its data-fid. Falls back to a heading, and retries after one frame.
  function refocus(fid, fallback) {
    const find = id => document.querySelector(`#st-page [data-fid="${id}"]`);
    const el = find(fid);
    if (el && !el.disabled) return el.focus({preventScroll: true});
    const alt = find(fallback || 'h-layout');
    if (alt) alt.focus({preventScroll: true});
    if (!el) requestAnimationFrame(() => {
      const late = find(fid);
      if (late && !late.disabled) late.focus({preventScroll: true});
    });
  }

  function renderKey() {
    const wrap = document.querySelector('#st-page [data-st-key-wrap]');
    if (wrap) wrap.innerHTML = keyHTML();
  }

  // Brings every control on the open page in line with the stored settings.
  function sync() {
    const root = document.getElementById('st-page');
    if (!root) return;
    const s = S(), on2015 = s.ui === '2015';
    root.querySelectorAll('[data-set]').forEach(el => {
      const k = el.dataset.set;
      if (el.type === 'radio') el.checked = String(s[k]) === el.value;
      else if (el.type === 'checkbox') el.checked = !!s[k];
    });
    root.querySelectorAll('[data-set="theme"]').forEach(el => { el.disabled = on2015; });
    const note = root.querySelector('[data-note="2015"]');
    if (note) note.hidden = !on2015;
    root.querySelectorAll('[data-count]').forEach(el => { el.textContent = pl(count(el.dataset.count), NOUN[el.dataset.count]); });
    root.querySelectorAll('[data-clear]').forEach(el => { el.disabled = count(el.dataset.clear) === 0; });
    const kb = root.querySelector('[data-st-key]');
    if (kb && kb.dataset.state !== (hasKey() ? 'saved' : 'empty')) renderKey();
  }

  function clearList(w) {
    const D = window.DT, def = LISTS[w], n = count(w);
    if (!D || !def || !n) return;
    if (!window.confirm(def.ask(n))) return;
    keep(() => { D.clear(w); sync(); refocus('h-data'); });
    D.toast(def.done);
  }

  function resetAll() {
    const D = window.DT;
    if (!D || !window.confirm(RESET_ASK)) return;
    keep(() => { D.resetSettings(); sync(); refocus('reset', 'h-layout'); });
    D.toast('Settings reset to the defaults.');
  }

  function saveKey() {
    const D = window.DT, input = document.getElementById('st-key');
    const k = input ? input.value.trim() : '';
    if (!D) return;
    if (!k) {
      D.toast('Paste an API key first.');
      if (input) input.focus();
      return;
    }
    keep(() => { D.setKey(k); renderKey(); refocus('key-remove', 'h-comments'); });
    D.toast('API key saved in this browser.');
  }

  function removeKey() {
    const D = window.DT;
    if (!D || !window.confirm(KEY_REMOVE_ASK)) return;
    keep(() => { D.removeKey(); renderKey(); refocus('key-input', 'h-comments'); });
    D.toast('API key removed.');
  }

  document.addEventListener('change', e => {
    const el = e.target;
    if (!el || !el.dataset || !el.dataset.set || !el.closest('#st-page')) return;
    const D = window.DT;
    if (!D) return;
    const key = el.dataset.set, value = el.type === 'checkbox' ? el.checked : el.value, fid = el.dataset.fid;
    keep(() => { D.set(key, value); sync(); refocus(fid, 'h-layout'); });
    D.toast(CHANGED[key] ? CHANGED[key](S()) : 'Saved.');
  });

  document.addEventListener('click', e => {
    const btn = e.target.closest && e.target.closest('#st-page [data-clear], #st-page [data-st]');
    if (!btn || btn.disabled) return;
    if (btn.dataset.clear) return clearList(btn.dataset.clear);
    if (btn.dataset.st === 'reset') return resetAll();
    if (btn.dataset.st === 'removekey') return removeKey();
  });

  document.addEventListener('submit', e => {
    const form = e.target;
    if (!form || !form.dataset || form.dataset.stForm !== 'key' || !form.closest('#st-page')) return;
    e.preventDefault();
    saveKey();
  });

  document.addEventListener('dt:setting', () => sync());

  if (window.DT) window.DT.settingsPage = settingsPage;
})();
