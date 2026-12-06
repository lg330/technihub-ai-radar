/* rAIdar language layer (Arabic, Spanish, French), chief editor's decision 6 Dec 2026.
   The /ar/, /es/ and /fr/ pages are copies of the English page with window.RAIDAR_LANG set. This script swaps every
   visible text and label for its translation: interface wording from i18n/<lang>.json (numbers and months are
   placeholders, so "32 AI harms reported since 16 Nov" matches one entry), live headlines and stories from
   data/i18n_dyn.json (kept up to date by the translation task). Anything not translated yet stays in English. */
(() => {
  const L = window.RAIDAR_LANG;
  if (!L) return;
  const MO = /\b(January|February|March|April|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\b/g;
  const NUM = /\d+(?:[.,:]\d+)*/g;
  const MKEY = {January: 'Jan', February: 'Feb', March: 'Mar', April: 'Apr', June: 'Jun', July: 'Jul', August: 'Aug', September: 'Sep', Sept: 'Sep', October: 'Oct', November: 'Nov', December: 'Dec'};
  let D = {}, R = [], MON = {}, DYN = {};
  const cache = new Map(), done = new WeakMap();
  const norm = s => { const ms = [], ns = []; const k = s.replace(MO, m => { ms.push(m); return '{m}'; }).replace(NUM, n => { ns.push(n); return '{n}'; }); return [k, ns, ms]; };
  const fill = (tpl, ns, ms) => { let i = 0, j = 0;
    return tpl.replace(/\{([nm])(\d?)\}/g, (_, t, d) => {
      if (t === 'n') return d !== '' ? (ns[+d] ?? '') : (ns[i++] ?? '');
      const m = d !== '' ? ms[+d] : ms[j++]; return m ? (MON[MKEY[m] || m] || m) : ''; }); };
  function tr(s) {
    if (!s || !/[A-Za-z]{2}/.test(s)) return s;
    if (cache.has(s)) return cache.get(s);
    const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0], t = s.trim();
    let out = null;
    const dyn = DYN[t];
    if (dyn && dyn[L]) out = dyn[L];
    if (out == null) { const [k, ns, ms] = norm(t); if (D[k] != null) out = fill(D[k], ns, ms); }
    if (out == null) for (const [re, tpl] of R) { const m = t.match(re); if (m) { out = tpl.replace(/\$(\d)/g, (_, i) => tr(m[+i] || '')); break; } }
    if (out == null && t.includes(' · ')) { const parts = t.split(' · '), tp = parts.map(p => tr(p)); if (tp.some((p, i) => p !== parts[i])) out = tp.join(' · '); }
    if (out == null && /^[^:]{2,40}: /.test(t)) { const i = t.indexOf(': '), a = t.slice(0, i), b = t.slice(i + 2), ta = tr(a + ':'), tb = tr(b);
      if (ta !== a + ':' || tb !== b) out = ta + ' ' + tb; }
    const res = out == null ? s : lead + out + trail;
    if (cache.size < 20000) cache.set(s, res);
    return res;
  }
  const SKIP = /^(SCRIPT|STYLE|CODE|PRE|TEXTAREA|NOSCRIPT)$/;
  const ATTRS = ['title', 'aria-label', 'placeholder', 'alt'];
  function textNode(n) {
    if (done.get(n) === n.nodeValue) return;
    const p = n.parentElement;
    if (!p || SKIP.test(p.tagName) || p.closest('[translate="no"],.notranslate')) return;
    const v = tr(n.nodeValue);
    if (v !== n.nodeValue) n.nodeValue = v;
    done.set(n, n.nodeValue);
  }
  function el(e) {
    if (e.nodeType !== 1 || SKIP.test(e.tagName) || e.closest('[translate="no"],.notranslate')) return;
    for (const a of ATTRS) { const v = e.getAttribute(a); if (v) { const t = tr(v); if (t !== v) e.setAttribute(a, t); } }
  }
  function walk(root) {
    if (root.nodeType === 3) return textNode(root);
    if (root.nodeType !== 1) return;
    el(root);
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n; while ((n = w.nextNode())) n.nodeType === 3 ? textNode(n) : el(n);
  }
  let busy = false;
  const mo = new MutationObserver(list => {
    if (busy) return; busy = true;
    try { for (const m of list) {
      if (m.type === 'characterData') textNode(m.target);
      else if (m.type === 'attributes') el(m.target);
      else m.addedNodes.forEach(walk);
    } } finally { busy = false; }
  });
  // in-page links: the page sits one folder down (<base href="../">), so "#section" must scroll here, not open the English page
  document.addEventListener('click', ev => {
    const a = ev.target.closest && ev.target.closest('a[href^="#"]'); if (!a) return;
    const id = a.getAttribute('href').slice(1); ev.preventDefault();
    const t = id && document.getElementById(id); if (t) t.scrollIntoView({behavior: 'smooth', block: 'start'});
    history.replaceState(null, '', location.pathname + (id ? '#' + id : ''));
  }, true);
  const j = u => fetch(u, {cache: 'no-store'}).then(r => r.ok ? r.json() : {}).catch(() => ({}));
  Promise.all([j('i18n/' + L + '.json'), j('data/i18n_dyn.json')]).then(([ui, dy]) => {
    D = ui.dict || {}; MON = ui.months || {}; DYN = dy.items || dy || {};
    R = (ui.rules || []).map(([p, t]) => [new RegExp(p), t]);
    document.querySelectorAll('.langs a').forEach(a => a.classList.toggle('on', a.dataset.l === L));
    walk(document.body);
    mo.observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS});
    if (location.hash) { const t = document.getElementById(location.hash.slice(1)); if (t) setTimeout(() => t.scrollIntoView(), 300); }
  });
  window.raidarTr = tr;
})();
