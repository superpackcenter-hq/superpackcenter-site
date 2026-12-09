/* Super Pack Center online coloring tool.
   Two stacked canvases: the color layer (bottom) and the line art (top, transparent where the paper is white).
   Bucket fill follows the black outlines of the drawing, brush and eraser only touch the color layer,
   so the outlines are never damaged. Works with mouse, touch and pen through Pointer Events. */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const root = $('#ct');
  if (!root) return;
  const track = (n, p) => window.spcTrack && window.spcTrack(n, p);
  const toast = m => window.spcToast && window.spcToast(m);

  const viewport = $('#ct-viewport'), box = $('#ct-box'), loading = $('#ct-loading');
  const colorC = $('#ct-color-canvas'), lineC = $('#ct-line-canvas');
  const colorX = colorC.getContext('2d', { willReadFrequently: true });
  const lineX = lineC.getContext('2d');
  const titleEl = $('#ct-title'), picker = $('#ct-picker');
  const undoBtn = $('#ct-undo'), redoBtn = $('#ct-redo'), zoomLabel = $('#ct-zoom-label');
  const sizeIn = $('#ct-size'), sizeVal = $('#ct-size-val'), colorIn = $('#ct-color'), currentEl = $('#ct-current');

  const COARSE = matchMedia('(pointer: coarse)').matches;
  const MAX_UNDO = COARSE ? 12 : 30;
  const WALL_LUM = 170;           // pixels darker than this are outlines
  let W = 0, H = 0, wall = null, item = null;
  let tool = 'fill', color = '#F0523F', size = 18;
  let zoom = 1, fit = 1;
  let undo = [], redo = [], dirty = false, busy = false;

  /* ---------------- tools, colors, size ---------------- */
  function setTool(t) {
    tool = t;
    $$('[data-tool]', root).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.tool === t)));
    box.classList.toggle('mode-hand', t === 'hand');
    sizeIn.closest('.ct-group').style.opacity = (t === 'brush' || t === 'eraser') ? '1' : '.55';
  }
  function setColor(c) {
    color = c;
    colorIn.value = c;
    currentEl.style.background = c;
    $$('[data-color]', root).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.color.toLowerCase() === c.toLowerCase())));
    if (tool === 'eraser' || tool === 'hand') setTool('fill');
  }
  $$('[data-tool]', root).forEach(b => b.addEventListener('click', () => setTool(b.dataset.tool)));
  $$('[data-color]', root).forEach(b => b.addEventListener('click', () => setColor(b.dataset.color)));
  colorIn.addEventListener('input', () => setColor(colorIn.value));
  sizeIn.addEventListener('input', () => { size = Number(sizeIn.value); sizeVal.textContent = size; });

  /* ---------------- history ---------------- */
  function snapshot() { return colorX.getImageData(0, 0, W, H); }
  function pushUndo() {
    undo.push(snapshot());
    if (undo.length > MAX_UNDO) undo.shift();
    redo = [];
    dirty = true;
    syncHistory();
  }
  function syncHistory() { undoBtn.disabled = !undo.length; redoBtn.disabled = !redo.length; }
  function doUndo() { if (!undo.length) return; redo.push(snapshot()); colorX.putImageData(undo.pop(), 0, 0); syncHistory(); }
  function doRedo() { if (!redo.length) return; undo.push(snapshot()); colorX.putImageData(redo.pop(), 0, 0); syncHistory(); }
  undoBtn.addEventListener('click', doUndo);
  redoBtn.addEventListener('click', doRedo);
  $('#ct-clear').addEventListener('click', () => {
    if (!W) return;
    if (dirty && !confirmClear()) return;
    pushUndo(); colorX.fillStyle = '#fff'; colorX.fillRect(0, 0, W, H);
    track('color_clear', { item_id: item && item.slug });
  });
  function confirmClear() { return window.confirm ? window.confirm('Clear all colors and start again?') : true; }

  /* ---------------- loading a drawing ---------------- */
  async function load(slug, fromPicker) {
    const { items } = await window.spcCatalog();
    const it = items.find(i => i.slug === slug);
    if (!it) { root.hidden = true; picker.scrollIntoView(); return; }
    if (dirty && item && item.slug !== slug && !window.confirm('Leave this picture? Your colors will be lost unless you save it first.')) return;
    item = it;
    root.hidden = false;
    titleEl.textContent = `Coloring: ${it.name}`;
    $('#ct-page-link').href = it.url;
    $('#ct-pdf-link').href = it.pdf;
    loading.hidden = false;
    const img = new Image();
    img.decoding = 'async';
    img.src = it.image;
    try { await img.decode(); } catch { await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; }).catch(() => null); }
    if (!img.naturalWidth) { loading.textContent = 'Sorry, this picture could not be loaded.'; return; }
    W = img.naturalWidth; H = img.naturalHeight;
    [colorC, lineC].forEach(c => { c.width = W; c.height = H; });
    colorX.fillStyle = '#fff'; colorX.fillRect(0, 0, W, H);
    // build the outline layer and the wall mask from the original picture
    const tmp = document.createElement('canvas'); tmp.width = W; tmp.height = H;
    const tx = tmp.getContext('2d', { willReadFrequently: true });
    tx.drawImage(img, 0, 0);
    const src = tx.getImageData(0, 0, W, H), d = src.data;
    wall = new Uint8Array(W * H);
    for (let i = 0, p = 0; i < d.length; i += 4, p++) {
      const lum = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
      if (lum < WALL_LUM) wall[p] = 1;
      const a = Math.min(255, Math.max(0, (255 - lum) * 1.25));
      d[i] = 20; d[i + 1] = 17; d[i + 2] = 33; d[i + 3] = a;
    }
    lineX.putImageData(src, 0, 0);
    undo = []; redo = []; dirty = false; syncHistory();
    loading.hidden = true;
    computeFit(); applyZoom(1);
    if (fromPicker) {
      const u = new URL(location.href); u.searchParams.set('page', slug); history.pushState({ slug }, '', u);
      root.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    document.title = `Color ${it.name} Online | Super Pack Center`;
    track('color_online_start', { item_id: slug });
  }

  /* ---------------- zoom ---------------- */
  function computeFit() {
    const vw = viewport.clientWidth - 28, vh = viewport.clientHeight - 28;
    fit = Math.max(0.1, Math.min(vw / W, vh / H));
  }
  function applyZoom(z, cx, cy) {
    const old = zoom;
    zoom = Math.min(4, Math.max(0.5, z));
    const scale = fit * zoom;
    const prevW = box.offsetWidth || 1;
    // keep the point under the cursor in place
    const rect = viewport.getBoundingClientRect();
    const px = cx === undefined ? viewport.clientWidth / 2 : cx - rect.left;
    const py = cy === undefined ? viewport.clientHeight / 2 : cy - rect.top;
    const fx = (viewport.scrollLeft + px) / (prevW + 28), fy = (viewport.scrollTop + py) / ((box.offsetHeight || 1) + 28);
    box.style.width = Math.round(W * scale) + 'px';
    box.style.height = Math.round(H * scale) + 'px';
    if (old !== zoom) {
      viewport.scrollLeft = fx * (box.offsetWidth + 28) - px;
      viewport.scrollTop = fy * (box.offsetHeight + 28) - py;
    }
    zoomLabel.textContent = Math.round(zoom * 100) + '%';
  }
  $('#ct-zoom-in').addEventListener('click', () => applyZoom(zoom * 1.25));
  $('#ct-zoom-out').addEventListener('click', () => applyZoom(zoom / 1.25));
  $('#ct-zoom-reset').addEventListener('click', () => { computeFit(); applyZoom(1); });
  viewport.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); applyZoom(zoom * (e.deltaY < 0 ? 1.12 : 1 / 1.12), e.clientX, e.clientY); }, { passive: false });
  addEventListener('resize', () => { if (W) { computeFit(); applyZoom(zoom); } });

  /* ---------------- pointer input ---------------- */
  const toImg = e => {
    const r = lineC.getBoundingClientRect();
    return { x: (e.clientX - r.left) * (W / r.width), y: (e.clientY - r.top) * (H / r.height) };
  };
  const pointers = new Map();
  let stroke = null, pan = null, pinch = null;
  lineC.addEventListener('pointerdown', e => {
    if (!W || busy) return;
    lineC.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) {           // two fingers: pinch zoom, cancel any stroke
      if (stroke) { doUndo(); redo = []; syncHistory(); stroke = null; }
      const [a, b] = [...pointers.values()];
      pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), z: zoom };
      return;
    }
    if (tool === 'hand') { pan = { x: e.clientX, y: e.clientY, sl: viewport.scrollLeft, st: viewport.scrollTop }; return; }
    const p = toImg(e);
    if (tool === 'fill') { fillAt(Math.floor(p.x), Math.floor(p.y)); return; }
    pushUndo();
    stroke = { last: p };
    colorX.lineCap = 'round'; colorX.lineJoin = 'round';
    colorX.strokeStyle = colorX.fillStyle = tool === 'eraser' ? '#ffffff' : color;
    colorX.lineWidth = size * (e.pointerType === 'pen' && e.pressure ? (0.5 + e.pressure) : 1);
    colorX.beginPath(); colorX.arc(p.x, p.y, colorX.lineWidth / 2, 0, Math.PI * 2); colorX.fill();
  });
  lineC.addEventListener('pointermove', e => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      applyZoom(pinch.z * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d, (a.x + b.x) / 2, (a.y + b.y) / 2);
      return;
    }
    if (pan) { viewport.scrollLeft = pan.sl - (e.clientX - pan.x); viewport.scrollTop = pan.st - (e.clientY - pan.y); return; }
    if (!stroke) return;
    const evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [e];
    for (const ev of evs) {
      const p = toImg(ev);
      if (ev.pointerType === 'pen' && ev.pressure) colorX.lineWidth = size * (0.5 + ev.pressure);
      colorX.beginPath(); colorX.moveTo(stroke.last.x, stroke.last.y); colorX.lineTo(p.x, p.y); colorX.stroke();
      stroke.last = p;
    }
  });
  const end = e => { pointers.delete(e.pointerId); if (pointers.size < 2) pinch = null; stroke = null; pan = null; };
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(t => lineC.addEventListener(t, end));

  /* ---------------- bucket fill bounded by the outlines ---------------- */
  function hexToRgb(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function fillAt(x0, y0) {
    if (x0 < 0 || y0 < 0 || x0 >= W || y0 >= H) return;
    let start = y0 * W + x0;
    if (wall[start]) {                       // tapped on a line: look for the nearest open pixel within 4px
      let found = -1;
      for (let r = 1; r <= 4 && found < 0; r++) for (let dy = -r; dy <= r && found < 0; dy++) for (let dx = -r; dx <= r; dx++) {
        const x = x0 + dx, y = y0 + dy; if (x < 0 || y < 0 || x >= W || y >= H) continue;
        if (!wall[y * W + x]) { found = y * W + x; break; }
      }
      if (found < 0) { toast('Tap inside a white space to fill it'); return; }
      start = found;
    }
    busy = true;
    pushUndo();
    const img = colorX.getImageData(0, 0, W, H), px = img.data;
    const [r, g, b] = hexToRgb(color);
    const seen = new Uint8Array(W * H);
    const stack = [start];
    const filled = [];
    while (stack.length) {                    // scanline flood fill over the open (non-outline) area
      const p = stack.pop();
      if (seen[p] || wall[p]) continue;
      const x = p % W, y = (p - x) / W, row = y * W;
      let x1 = x, x2 = x;
      while (x1 > 0 && !wall[row + x1 - 1] && !seen[row + x1 - 1]) x1--;
      while (x2 < W - 1 && !wall[row + x2 + 1] && !seen[row + x2 + 1]) x2++;
      for (let i = x1; i <= x2; i++) { seen[row + i] = 1; filled.push(row + i); }
      for (const ny of [y - 1, y + 1]) {
        if (ny < 0 || ny >= H) continue;
        const nrow = ny * W;
        let inRun = false;
        for (let i = x1; i <= x2; i++) {
          const q = nrow + i, open = !wall[q] && !seen[q];
          if (open && !inRun) stack.push(q);
          inRun = open;
        }
      }
    }
    for (const p of filled) { const i = p * 4; px[i] = r; px[i + 1] = g; px[i + 2] = b; px[i + 3] = 255; }
    // tuck the color 2px under the soft edges of the outlines so no white halo is left
    for (let pass = 0; pass < 2; pass++) {
      const edge = [];
      for (const p of filled) {
        const x = p % W;
        if (x > 0 && wall[p - 1] && !seen[p - 1]) edge.push(p - 1);
        if (x < W - 1 && wall[p + 1] && !seen[p + 1]) edge.push(p + 1);
        if (p >= W && wall[p - W] && !seen[p - W]) edge.push(p - W);
        if (p < W * (H - 1) && wall[p + W] && !seen[p + W]) edge.push(p + W);
      }
      filled.length = 0;
      for (const p of edge) { if (seen[p]) continue; seen[p] = 1; filled.push(p); const i = p * 4; px[i] = r; px[i + 1] = g; px[i + 2] = b; px[i + 3] = 255; }
    }
    colorX.putImageData(img, 0, 0);
    busy = false;
  }

  /* ---------------- save, print, full screen ---------------- */
  function composite() {
    const out = document.createElement('canvas'); out.width = W; out.height = H;
    const ox = out.getContext('2d'); ox.drawImage(colorC, 0, 0); ox.drawImage(lineC, 0, 0);
    return out;
  }
  $('#ct-save').addEventListener('click', () => {
    if (!W) return;
    composite().toBlob(blob => {
      if (!blob) { toast('Sorry, saving failed. Try again.'); return; }
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${item.slug}-colored-superpackcenter.png`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      dirty = false;
      toast('Picture saved');
      track('color_save_png', { item_id: item.slug });
    }, 'image/png');
  });
  $('#ct-print').addEventListener('click', () => {
    if (!W) return;
    window.spcPrintImage(composite().toDataURL('image/png'), `${item.name} coloring page`);
    track('color_print', { item_id: item.slug });
  });
  const fullBtn = $('#ct-full');
  fullBtn.addEventListener('click', async () => {
    const on = document.fullscreenElement === root || root.classList.contains('ct-full');
    if (on) { if (document.fullscreenElement) await document.exitFullscreen().catch(() => {}); root.classList.remove('ct-full'); }
    else if (root.requestFullscreen) { try { await root.requestFullscreen(); } catch { root.classList.add('ct-full'); } }
    else root.classList.add('ct-full');
    setTimeout(() => { computeFit(); applyZoom(zoom); }, 120);
  });
  document.addEventListener('fullscreenchange', () => {
    fullBtn.querySelector('span').textContent = document.fullscreenElement === root ? 'Exit full screen' : 'Full screen';
    setTimeout(() => { computeFit(); applyZoom(zoom); }, 120);
  });

  /* ---------------- keyboard shortcuts ---------------- */
  document.addEventListener('keydown', e => {
    if (root.hidden || /input|select|textarea/i.test(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === 'z') { e.preventDefault(); e.shiftKey ? doRedo() : doUndo(); return; }
    if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); doRedo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (k === 'f') setTool('fill'); else if (k === 'b') setTool('brush'); else if (k === 'e') setTool('eraser'); else if (k === 'h') setTool('hand');
    else if (k === '+' || k === '=') applyZoom(zoom * 1.25); else if (k === '-') applyZoom(zoom / 1.25);
    else if (k === 'escape' && root.classList.contains('ct-full')) root.classList.remove('ct-full');
  });

  /* ---------------- picture picker ---------------- */
  document.addEventListener('click', e => {
    const a = e.target.closest('.ct-pick[data-slug]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault();
    load(a.dataset.slug, true);
  });
  $('#ct-change').addEventListener('click', () => picker.scrollIntoView({ behavior: 'smooth' }));
  addEventListener('popstate', () => { const s = new URLSearchParams(location.search).get('page'); if (s) load(s); });
  addEventListener('beforeunload', e => { if (dirty) { e.preventDefault(); e.returnValue = ''; } });

  setTool('fill'); setColor(color); sizeVal.textContent = size;
  const initial = new URLSearchParams(location.search).get('page');
  const start = () => { if (initial && /^[a-z0-9-]+$/.test(initial)) load(initial); else root.hidden = true; };
  if (window.spcCatalog) start(); else addEventListener('DOMContentLoaded', start, { once: true });
  window.spcColorTool = { load, fillAt: (x, y) => fillAt(x, y), state: () => ({ W, H, tool, color, undo: undo.length, redo: redo.length, zoom }) };
})();
