/* Super Pack Center platform script: favorites, recently viewed, sharing, printing, library search and filters,
   analytics events and (optional) ad slots. No personal data is collected: favorites live only in this browser. */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const FAV_KEY = 'spc_favs', RECENT_KEY = 'spc_recent', MAX_RECENT = 12;

  /* ---------- safe storage (private mode / blocked storage never breaks the page) ---------- */
  const store = {
    get(k) { try { const v = JSON.parse(localStorage.getItem(k) || '[]'); return Array.isArray(v) ? v.filter(x => typeof x === 'string') : []; } catch { return []; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ } }
  };

  /* ---------- analytics helper: uses the site's gtag when present (Consent Mode decides what is stored) ---------- */
  const track = (name, params = {}) => { try { if (typeof window.gtag === 'function') window.gtag('event', name, params); } catch { /* ignore */ } };
  window.spcTrack = track;

  /* ---------- toast ---------- */
  let toastEl, toastTimer;
  function toast(msg) {
    if (!toastEl) { toastEl = document.createElement('div'); toastEl.className = 'pf-toast'; toastEl.setAttribute('role', 'status'); toastEl.setAttribute('aria-live', 'polite'); document.body.appendChild(toastEl); }
    toastEl.textContent = msg; toastEl.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => toastEl.classList.remove('show'), 2200);
  }
  window.spcToast = toast;

  /* ---------- catalog (loaded only when a feature needs it) ---------- */
  let catalogPromise;
  const loadCatalog = () => (catalogPromise ||= fetch('/data/catalog.json', { cache: 'no-cache' }).then(r => r.ok ? r.json() : { items: [] }).catch(() => ({ items: [] })));
  window.spcCatalog = loadCatalog;

  /* ---------- favorites ---------- */
  const favs = () => store.get(FAV_KEY);
  const isFav = slug => favs().includes(slug);
  function setFav(slug, on) {
    const list = favs().filter(s => s !== slug);
    if (on) list.unshift(slug);
    store.set(FAV_KEY, list.slice(0, 200));
    refreshFavUI();
  }
  function refreshFavUI() {
    const list = favs();
    $$('[data-fav]').forEach(b => {
      const on = list.includes(b.dataset.fav);
      b.setAttribute('aria-pressed', String(on));
      const label = b.querySelector('.fav-label');
      if (label) label.textContent = on ? 'Saved' : 'Save';
      b.setAttribute('aria-label', (on ? 'Remove from favorites: ' : 'Save to favorites: ') + (b.dataset.name || 'this page'));
    });
    $$('.nav-fav-count').forEach(c => { c.textContent = list.length; c.hidden = list.length === 0; });
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-fav]');
    if (!b) return;
    e.preventDefault();
    const on = !isFav(b.dataset.fav);
    setFav(b.dataset.fav, on);
    toast(on ? 'Saved to your favorites' : 'Removed from favorites');
    track(on ? 'favorite_add' : 'favorite_remove', { item_id: b.dataset.fav });
    if (!on && b.closest('#fav-list')) renderFavorites();
  });

  /* ---------- recently viewed: recorded on single coloring page visits ---------- */
  const pageSlug = document.body.dataset.slug || (location.pathname.match(/^\/coloring-pages\/[a-z-]+\/([a-z0-9-]+)\/$/) || [])[1];
  if (pageSlug && $('.pack-cover')) {
    const recent = store.get(RECENT_KEY).filter(s => s !== pageSlug);
    recent.unshift(pageSlug);
    store.set(RECENT_KEY, recent.slice(0, MAX_RECENT));
  }

  /* ---------- sharing ---------- */
  const shareData = el => ({
    url: el.dataset.url || location.href.split('#')[0].split('?')[0],
    title: el.dataset.title || document.title
  });
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-share]');
    if (!b) return;
    const kind = b.dataset.share;
    const { url, title } = shareData(b.closest('[data-share-root]') || b);
    if (kind === 'copy') {
      e.preventDefault();
      try { await navigator.clipboard.writeText(url); toast('Link copied'); }
      catch { const t = document.createElement('input'); t.value = url; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); toast('Link copied'); } catch { toast('Copy this link: ' + url); } t.remove(); }
    } else if (kind === 'native') {
      e.preventDefault();
      try { await navigator.share({ title, url }); } catch { /* user cancelled */ }
    }
    track('share', { method: kind, item_id: pageSlug || location.pathname });
  });
  if (navigator.share) $$('[data-share="native"]').forEach(b => { b.hidden = false; });

  /* ---------- print a coloring page image ---------- */
  function printImage(src, title) {
    const w = window.open('', '_blank', 'width=900,height=1100');
    if (!w) { toast('Please allow pop-ups to print, or download the PDF.'); return; }
    const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(title)}</title><style>
      @page{size:auto;margin:10mm}html,body{margin:0;height:100%;background:#fff}
      .p{height:100vh;display:flex;align-items:center;justify-content:center}img{max-width:100%;max-height:100%;object-fit:contain}
      </style></head><body><div class="p"><img src="${esc(src)}" alt="${esc(title)}"></div>
      <script>const i=document.images[0];function go(){setTimeout(()=>{window.focus();window.print();},150)}i.complete?go():i.onload=go;<\/script></body></html>`);
    w.document.close();
  }
  window.spcPrintImage = printImage;
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-print-img]');
    if (!b) return;
    e.preventDefault();
    printImage(b.dataset.printImg, b.dataset.printTitle || document.title);
    track('print_click', { item_id: pageSlug || b.dataset.printImg });
  });

  /* ---------- download tracking for A4 vs Letter (pdf_download is already sent by the consent snippet) ---------- */
  document.addEventListener('click', e => {
    const a = e.target.closest('a[href$=".pdf"]');
    if (a) track('pdf_format', { format: /-a4\.pdf$/.test(a.getAttribute('href')) ? 'a4' : 'letter', file_name: a.getAttribute('href').split('/').pop() });
  }, true);

  /* ---------- library: search, filters, sort, load more ---------- */
  function initLibrary() {
    const grid = $('#lib-grid');
    if (!grid) return;
    const cards = $$('.lib-card', grid);
    const q = $('#lib-q'), age = $('#lib-age'), diff = $('#lib-diff'), sort = $('#lib-sort');
    const chips = $$('.lib-chips [data-cat]');
    const countEl = $('#lib-count'), moreBtn = $('#lib-more'), empty = $('#lib-empty'), reset = $('#lib-reset');
    const PAGE = 24;
    let limit = PAGE, cat = 'all', searchTimer;
    const params = new URLSearchParams(location.search);
    if (params.get('q')) q.value = params.get('q');
    if (params.get('cat') && chips.some(c => c.dataset.cat === params.get('cat'))) cat = params.get('cat');
    if (params.get('age')) age.value = params.get('age');
    if (params.get('difficulty')) diff.value = params.get('difficulty');
    if (params.get('sort')) sort.value = params.get('sort');
    const norm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
    function apply(fromUser) {
      const terms = norm(q.value.trim()).split(/\s+/).filter(Boolean);
      chips.forEach(c => c.setAttribute('aria-pressed', String(c.dataset.cat === cat)));
      let list = cards.filter(c => {
        if (cat !== 'all' && !c.dataset.cats.split(' ').includes(cat)) return false;
        if (age.value && !c.dataset.ages.split(' ').includes(age.value)) return false;
        if (diff.value && c.dataset.diff !== diff.value) return false;
        if (terms.length) { const hay = norm(c.dataset.kw); if (!terms.every(t => hay.includes(t))) return false; }
        return true;
      });
      const by = sort.value;
      list.sort((a, b) => by === 'az' ? a.dataset.name.localeCompare(b.dataset.name)
        : by === 'featured' ? (Number(b.dataset.feat) - Number(a.dataset.feat)) || b.dataset.date.localeCompare(a.dataset.date)
        : b.dataset.date.localeCompare(a.dataset.date) || a.dataset.name.localeCompare(b.dataset.name));
      cards.forEach(c => { c.hidden = true; });
      list.forEach((c, i) => { grid.appendChild(c); c.hidden = i >= limit; });
      countEl.textContent = list.length === cards.length && !terms.length ? `${list.length} coloring pages` : `${list.length} of ${cards.length} coloring pages`;
      moreBtn.hidden = list.length <= limit;
      empty.hidden = list.length > 0;
      const p = new URLSearchParams();
      if (q.value.trim()) p.set('q', q.value.trim());
      if (cat !== 'all') p.set('cat', cat);
      if (age.value) p.set('age', age.value);
      if (diff.value) p.set('difficulty', diff.value);
      if (sort.value !== 'new') p.set('sort', sort.value);
      history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p : ''));
      if (fromUser === 'search' && terms.length) track('search', { search_term: q.value.trim() });
      if (fromUser === 'filter') track('library_filter', { category: cat, age: age.value || 'all', difficulty: diff.value || 'all', sort: sort.value });
    }
    q.addEventListener('input', () => { limit = PAGE; clearTimeout(searchTimer); searchTimer = setTimeout(() => apply('search'), 350); });
    q.closest('form')?.addEventListener('submit', e => { e.preventDefault(); limit = PAGE; apply('search'); });
    [age, diff, sort].forEach(s => s.addEventListener('change', () => { limit = PAGE; apply('filter'); }));
    chips.forEach(c => c.addEventListener('click', () => { cat = c.dataset.cat; limit = PAGE; apply('filter'); }));
    moreBtn.addEventListener('click', () => { limit += PAGE; apply(); });
    reset.addEventListener('click', () => { q.value = ''; age.value = ''; diff.value = ''; sort.value = 'new'; cat = 'all'; limit = PAGE; apply('filter'); q.focus(); });
    apply();
  }

  /* ---------- rendering helpers for favorites / recent lists ---------- */
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const heart = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-9.3-9.2C1.5 8.2 3.4 4.5 7 4.5c2.1 0 3.6 1.2 5 3 1.4-1.8 2.9-3 5-3 3.6 0 5.5 3.7 4.3 6.8-1.8 4.6-9.3 9.2-9.3 9.2z"/></svg>';
  function cardHTML(it) {
    return `<li class="lib-card"><a class="lib-thumb" href="${esc(it.url)}"><picture><source srcset="${esc(it.webp)}" type="image/webp"><img src="${esc(it.thumb || it.image)}" width="480" height="621" alt="${esc(it.alt)}" loading="lazy" decoding="async"></picture></a>
      <div class="lib-body"><h3 class="lib-title"><a href="${esc(it.url)}">${esc(it.name)} coloring page</a></h3>
      <p class="lib-meta"><span class="badge badge-${esc(it.difficulty)}">${esc(it.difficultyLabel)}</span><span class="badge">${esc(it.agesLabel)}</span></p>
      <div class="lib-actions"><a class="btn btn-small" href="/color-online/?page=${esc(it.slug)}">Color online</a><a class="btn btn-small btn-secondary" href="${esc(it.pdf)}" download>PDF</a>
      <button class="fav-btn fav-compact" type="button" data-fav="${esc(it.slug)}" data-name="${esc(it.name)}" aria-pressed="false">${heart}</button></div></div></li>`;
  }
  async function renderFavorites() {
    const box = $('#fav-list');
    if (!box) return;
    const { items } = await loadCatalog();
    const by = Object.fromEntries(items.map(i => [i.slug, i]));
    const list = favs().map(s => by[s]).filter(Boolean);
    box.innerHTML = list.map(cardHTML).join('');
    $('#fav-empty').hidden = list.length > 0;
    $('#fav-count').textContent = list.length ? `${list.length} saved ${list.length === 1 ? 'page' : 'pages'}` : '';
    refreshFavUI();
  }
  async function renderRecent() {
    const wrap = $('#recent-wrap'), box = $('#recent-list');
    if (!wrap || !box) return;
    const slugs = store.get(RECENT_KEY).filter(s => s !== pageSlug).slice(0, Number(box.dataset.max || 6));
    if (!slugs.length) return;
    const { items } = await loadCatalog();
    const by = Object.fromEntries(items.map(i => [i.slug, i]));
    const list = slugs.map(s => by[s]).filter(Boolean);
    if (!list.length) return;
    box.innerHTML = box.classList.contains('mini-grid')
      ? list.map(it => `<li><a href="${esc(it.url)}"><img src="${esc(it.thumb || it.image)}" width="480" height="621" alt="${esc(it.alt)}" loading="lazy">${esc(it.name)}</a></li>`).join('')
      : list.map(cardHTML).join('');
    wrap.hidden = false;
    refreshFavUI();
  }

  /* ---------- optional ads: only when /assets/ads-config.js enables them AND consent was granted ---------- */
  function initAds() {
    const cfg = window.SPC_ADS;
    if (!cfg || !cfg.enabled || !/^ca-pub-\d{10,}$/.test(cfg.client || '')) return;
    let consent = null; try { consent = localStorage.getItem('spc_consent'); } catch { /* ignore */ }
    if (cfg.requireConsent !== false && consent !== 'yes') return;
    const slots = $$('.ad-slot[data-ad]').filter(el => cfg.slots && cfg.slots[el.dataset.ad]);
    if (!slots.length) return;
    window.adsbygoogle = window.adsbygoogle || [];
    if (cfg.nonPersonalized !== false) window.adsbygoogle.requestNonPersonalizedAds = 1;
    const s = document.createElement('script');
    s.async = true; s.crossOrigin = 'anonymous';
    s.src = 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(cfg.client);
    document.head.appendChild(s);
    slots.forEach(el => {
      el.classList.add('ad-on');
      el.innerHTML = `<ins class="adsbygoogle" style="display:block" data-ad-client="${esc(cfg.client)}" data-ad-slot="${esc(cfg.slots[el.dataset.ad])}" data-ad-format="auto" data-full-width-responsive="true"></ins>`;
      try { window.adsbygoogle.push({}); } catch { /* ignore */ }
    });
  }

  /* ---------- homepage / anywhere: search form that sends to the library ---------- */
  $$('form[data-search-redirect]').forEach(f => f.addEventListener('submit', e => {
    const v = (f.querySelector('input[type="search"]').value || '').trim();
    if (!v) { e.preventDefault(); location.href = '/coloring-pages/'; return; }
    track('search', { search_term: v });
  }));

  refreshFavUI();
  initLibrary();
  renderFavorites();
  renderRecent();
  initAds();
  addEventListener('storage', e => { if (e.key === FAV_KEY) { refreshFavUI(); renderFavorites(); } });
})();
