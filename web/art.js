'use strict';
/* Shared helpers: logo, theme, graphs drawn from real analysis data, animated loading scenes. */
const RN = {};
RN.esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
RN.fmt = v => v === true ? 'on' : v === false ? 'off' : String(v);
RN.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
RN.REPO = 'https://github.com/CosmicMagnetar/rootnote';
RN.sleep = ms => new Promise(r => setTimeout(r, ms));

RN.logoSymbol = `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><symbol id="rn-logo" viewBox="0 0 32 32">
<rect x="1.5" y="1.5" width="29" height="29" rx="8" class="lg-tile"/>
<path d="M12 7v15" class="lg-pole"/><path d="M12 7l11 4.2L12 15.4z" class="lg-flag"/>
<path d="M12 22v4M12 22c0 2.6-2.6 3.6-5 4M12 22c0 2.6 2.6 3.6 5 4" class="lg-root"/></symbol></svg>`;
RN.logo = '<svg class="logo" aria-hidden="true"><use href="#rn-logo"/></svg>';

/* Theme: system by default, explicit choice remembered */
RN.initTheme = btn => {
  try { const t = localStorage.getItem('rootnote-theme'); if (t) document.documentElement.dataset.theme = t; } catch (_) {}
  const eff = () => document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  const sync = () => { if (btn) btn.textContent = eff() === 'dark' ? 'Light mode' : 'Dark mode'; };
  if (btn) btn.addEventListener('click', () => {
    const n = eff() === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = n;
    try { localStorage.setItem('rootnote-theme', n); } catch (_) {}
    sync();
  });
  sync();
};

RN.copy = async (btn, text) => {
  const old = btn.textContent;
  try { await navigator.clipboard.writeText(text); btn.textContent = 'Copied'; } catch (_) { btn.textContent = 'Press Ctrl+C'; }
  setTimeout(() => { btn.textContent = old; }, 1500);
};

/* ---------- Lattice graph: every subset of the changed flags, coloured by the real test result ---------- */
RN.subsets = n => { const out = []; for (let m = 0; m < (1 << n); m++) out.push(m); return out; };
RN.popcount = m => { let c = 0; while (m) { c += m & 1; m >>= 1; } return c; };

RN.drawLattice = (el, a, opt = {}) => {
  const changed = a.changed_flags, n = changed.length;
  if (!n) { el.innerHTML = '<p class="muted">Healthy and failing settings are identical, so there is nothing to combine.</p>'; return; }
  const idx = new Map(changed.map((f, i) => [f, i]));
  const byMask = new Map();
  a.trials.forEach(t => { let m = 0; t.changes.forEach(c => { m |= 1 << idx.get(c); }); byMask.set(m, t); });
  const minimal = new Set(a.minimal_failure_signatures.map(s => s.reduce((m, f) => m | (1 << idx.get(f)), 0)));
  const W = opt.compact ? 520 : 860, H = opt.compact ? 250 : (n > 5 ? 520 : 380), mx = 56, my = 30;
  const layers = Array.from({length: n + 1}, () => []);
  RN.subsets(n).forEach(m => layers[RN.popcount(m)].push(m));
  const pos = new Map();
  layers.forEach((arr, k) => arr.forEach((m, j) => pos.set(m, [mx + k * (W - 2 * mx) / n, my + (j + 1) * (H - 2 * my) / (arr.length + 1)])));
  const r = n <= 4 ? (opt.compact ? 8 : 11) : n <= 6 ? 8 : 5.5;
  const state = t => !t ? 'x' : t.failed === true ? 'f' : t.failed === false ? 'p' : 'x';
  let edges = '', nodes = '', d = 0;
  if (n <= 6) {
    byMask.forEach((_, m) => { for (let i = 0; i < n; i++) if (!(m & (1 << i))) {
      const m2 = m | (1 << i), [x1, y1] = pos.get(m), [x2, y2] = pos.get(m2), s1 = state(byMask.get(m)), s2 = state(byMask.get(m2));
      const cls = s1 === 'p' && s2 === 'f' ? 'tip' : s1 === 'f' && s2 === 'f' ? 'ef' : s1 === 'p' && s2 === 'p' ? 'ep' : 'ex';
      edges += `<line class="e ${cls}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" style="--d:${(RN.popcount(m) * 140 + (d++ % 7) * 12)}ms"/>`;
    } });
  }
  pos.forEach(([x, y], m) => {
    const t = byMask.get(m), s = state(t);
    const label = m === 0 ? 'Healthy settings' : changed.filter((_, i) => m & (1 << i)).join(' + ');
    nodes += `<g class="nd ${s}${minimal.has(m) ? ' min' : ''}" tabindex="0" role="img" data-m="${m}" aria-label="${RN.esc(label)}: ${RN.esc(t ? t.result : 'no result')}" style="--d:${RN.popcount(m) * 140 + 60}ms"><circle cx="${x}" cy="${y}" r="${r}"/>${minimal.has(m) ? `<circle class="ring" cx="${x}" cy="${y}" r="${r + 5}"/>` : ''}</g>`;
  });
  const heads = layers.map((_, k) => `<text class="lh" x="${mx + k * (W - 2 * mx) / n}" y="${H - 6}" text-anchor="middle">${k === 0 ? 'none changed' : k + (k === 1 ? ' flag' : ' flags')}</text>`).join('');
  el.innerHTML = `<div class="lattice${opt.animate === false ? ' still' : ''}"><svg viewBox="0 0 ${W} ${H + 6}" role="group" aria-label="Every combination of the changed flags">${edges}${nodes}${heads}</svg><div class="lat-tip" hidden></div></div>`;
  const tip = el.querySelector('.lat-tip'), box = el.querySelector('.lattice');
  const show = (g, e) => {
    const m = +g.dataset.m, t = byMask.get(m);
    const rows = changed.map((f, i) => `${RN.esc(f)}: ${RN.esc(RN.fmt(t ? t.flags[f] : ''))}`).join('<br>');
    tip.innerHTML = `<strong class="${state(t) === 'f' ? 'bad' : state(t) === 'p' ? 'ok' : ''}">${RN.esc(t ? t.result : 'no result')}</strong><span>${rows}</span>`;
    tip.hidden = false;
    const b = box.getBoundingClientRect(), gb = g.getBoundingClientRect();
    tip.style.left = Math.min(Math.max(gb.left - b.left + gb.width / 2, 90), b.width - 90) + 'px';
    tip.style.top = (gb.top - b.top - 8) + 'px';
    if (opt.onSelect) opt.onSelect(t, m);
  };
  el.querySelectorAll('.nd').forEach(g => {
    g.addEventListener('mouseenter', e => show(g, e)); g.addEventListener('focus', e => show(g, e));
    g.addEventListener('mouseleave', () => { tip.hidden = true; }); g.addEventListener('blur', () => { tip.hidden = true; });
  });
};

/* ---------- Bars: how many combinations fail, grouped by how many flags were changed ---------- */
RN.drawBars = (el, a) => {
  const n = a.changed_flags.length, rows = Array.from({length: n + 1}, () => ({p: 0, f: 0, x: 0}));
  a.trials.forEach(t => { const k = t.changes.length; if (t.failed === true) rows[k].f++; else if (t.failed === false) rows[k].p++; else rows[k].x++; });
  const max = Math.max(...rows.map(r => r.p + r.f + r.x), 1);
  el.innerHTML = '<div class="bars" role="img" aria-label="Failing and passing combinations by number of flags changed">' + rows.map((r, k) => {
    const tot = r.p + r.f + r.x;
    return `<div class="bar-row" style="--i:${k}"><span class="bl">${k === 0 ? 'None' : k}</span><div class="bt" style="width:${tot / max * 100}%"><i class="bp" style="flex:${r.p}"></i><i class="bf" style="flex:${r.f}"></i><i class="bx" style="flex:${r.x}"></i></div><span class="bn">${r.f} of ${tot} fail</span></div>`;
  }).join('') + '</div>';
};

/* ---------- Animated loading scenes (pure SVG + CSS, no emoji) ---------- */
RN.scenes = {
  scan: () => `<svg viewBox="0 0 220 120" class="scene s-scan" aria-hidden="true">${[0, 1, 2, 3].map(i => `<g transform="translate(24 ${14 + i * 26})"><rect class="rail" width="172" height="14" rx="7"/><circle class="knob" style="--i:${i}" cx="7" cy="7" r="5.5"/></g>`).join('')}<rect class="beam" x="0" y="8" width="8" height="104" rx="4"/></svg>`,
  lattice: () => { const L = [[1], [1, 1, 1, 1], [1, 1, 1, 1, 1, 1], [1, 1, 1, 1], [1]]; let g = '', k = 0; L.forEach((c, i) => c.forEach((_, j) => { const x = 20 + i * 45, y = 60 + (j - (c.length - 1) / 2) * 17; g += `<circle class="n" style="--i:${k++}" cx="${x}" cy="${y}" r="4.5"/>`; })); return `<svg viewBox="0 0 220 120" class="scene s-lat" aria-hidden="true"><path class="ln" d="M20 60L65 26M20 60L65 94M65 43L110 26M65 77L110 94M110 43L155 60M110 77L155 60M155 43L200 60M155 77L200 60"/>${g}</svg>`; },
  diff: () => `<svg viewBox="0 0 220 120" class="scene s-diff" aria-hidden="true">${[0, 1, 2, 3].map(i => `<g transform="translate(14 ${12 + i * 26})"><rect class="a" style="--i:${i}" width="${70 + (i * 23) % 40}" height="10" rx="3"/><rect class="b ${i === 2 ? 'hot' : ''}" style="--i:${i}" x="110" width="${60 + (i * 31) % 50}" height="10" rx="3"/></g>`).join('')}</svg>`,
  check: () => `<svg viewBox="0 0 220 120" class="scene s-check" aria-hidden="true">${[0, 1, 2, 3].map(i => `<g transform="translate(18 ${12 + i * 26})" style="--i:${i}"><rect class="bx" width="16" height="16" rx="4"/><path class="tk" d="M3.5 8.5l3.2 3.2 6-7"/><rect class="tx" x="28" y="4" width="${110 + (i * 29) % 60}" height="8" rx="4"/></g>`).join('')}</svg>`,
  terminal: () => `<svg viewBox="0 0 220 120" class="scene s-term" aria-hidden="true"><rect class="win" x="10" y="8" width="200" height="104" rx="8"/><circle cx="24" cy="20" r="3" class="d"/><circle cx="35" cy="20" r="3" class="d"/><circle cx="46" cy="20" r="3" class="d"/>${[0, 1, 2].map(i => `<rect class="ln" style="--i:${i}" x="24" y="${36 + i * 20}" width="${100 + i * 28}" height="7" rx="3.5"/>`).join('')}<rect class="cur" x="24" y="96" width="9" height="11" rx="2"/></svg>`,
  plug: () => `<svg viewBox="0 0 220 120" class="scene s-plug" aria-hidden="true"><rect class="blk" x="14" y="40" width="54" height="40" rx="8"/><rect class="blk" x="152" y="40" width="54" height="40" rx="8"/><path class="wire" d="M68 60h84"/><circle class="pulse" cx="68" cy="60" r="4"/><circle class="pulse p2" cx="68" cy="60" r="4"/></svg>`
};
RN.loader = (name, caption) => `<div class="loader" role="status"><div class="loader-art">${RN.scenes[name]()}</div><p>${RN.esc(caption)}</p></div>`;
RN.withLoader = async (host, scene, caption, promise, minMs = 900) => {
  const prev = host.innerHTML; host.innerHTML = RN.loader(scene, caption);
  const t0 = performance.now();
  try {
    const out = await promise;
    const wait = RN.reduced ? 0 : Math.max(0, minMs - (performance.now() - t0));
    if (wait) await RN.sleep(wait);
    return out;
  } catch (e) { host.innerHTML = prev; throw e; }
};

/* Minimal JSON highlighter for read-only code blocks */
RN.hl = obj => RN.esc(JSON.stringify(obj, null, 2)).replace(/&quot;([^&]+?)&quot;(?=:)/g, '<span class="c-k">"$1"</span>').replace(/: &quot;(.*?)&quot;/g, ': <span class="c-s">"$1"</span>').replace(/: (true|false|\d+)/g, ': <span class="c-n">$1</span>');
