'use strict';
RN.initTheme(document.getElementById('theme-toggle'));
const $ = id => document.getElementById(id);
$('copy-install').onclick = e => RN.copy(e.currentTarget, 'git clone https://github.com/CosmicMagnetar/rootnote\ncd rootnote && python3 server.py');
document.querySelectorAll('[data-copy]').forEach(b => b.onclick = () => RN.copy(b, document.getElementById(b.dataset.copy).textContent));

const getJSON = async p => { const r = await fetch('/api/' + p); const v = await r.json(); if (!r.ok) throw new Error(v.error || 'Request failed'); return v; };
const cache = {};
let total = 0;
const analysis = id => cache[id] || (cache[id] = getJSON('scenarios/' + id + '/analyze').then(x => { total += x.configuration_count; document.getElementById('f-combo').textContent = total; return x; }));

(async function hero() {
  const host = $('hero-lattice');
  try {
    const list = (await getJSON('scenarios')).scenarios;
    $('f-scn').textContent = list.filter(s => s.builtin).length;
    const a = await RN.withLoader(host, 'lattice', 'Running the checkout test', analysis('checkout'), 1100);
    $('art-title').textContent = a.name + ' · ' + a.configuration_count + ' combinations';
    RN.drawLattice(host, a);
    renderTabs(list);
  } catch (e) {
    host.innerHTML = '<p class="muted">Start the server to see live results: <code>python3 server.py</code></p>';
    $('art-title').textContent = 'Server not reachable';
  }
})();

function renderTabs(list) {
  const tabs = $('live-tabs'), builtin = list.filter(s => s.builtin);
  tabs.innerHTML = builtin.map((s, i) => `<button class="tab" role="tab" aria-selected="${i === 0}" data-id="${s.id}">${RN.esc(s.name)}</button>`).join('');
  const open = async id => {
    tabs.querySelectorAll('.tab').forEach(t => t.setAttribute('aria-selected', t.dataset.id === id));
    const sc = builtin.find(s => s.id === id), panel = $('live-panel');
    try {
      const a = await RN.withLoader(panel, 'scan', 'Starting ' + sc.combinations + ' test runs', analysis(id), 900);
      const fix = a.minimum_repairs.map(r => r.changes.map(c => `${RN.esc(c.flag)}: ${RN.esc(RN.fmt(c.from))} to ${RN.esc(RN.fmt(c.to))}`).join(' and ')).slice(0, 4);
      panel.innerHTML = `<div class="lp-grid"><div class="lp-meta"><h3>${RN.esc(a.name)}</h3><p>${RN.esc(sc.description)}</p>
        <div class="kv-row"><span class="lbl">Smallest cause${a.minimal_failure_signatures.length > 1 ? 's' : ''}</span><div class="chips">${a.minimal_failure_signatures.map(s => `<span class="chip fail">${RN.esc(s.join(' + '))}</span>`).join('')}</div></div>
        <div class="kv-row"><span class="lbl">Verified fix${fix.length > 1 ? 'es' : ''}</span><div class="chips">${fix.map(f => `<span class="chip pass">${f}</span>`).join('') || '<span class="muted">None found</span>'}</div></div>
        <div class="kv-row"><span class="lbl">Evidence</span><span class="muted">${a.configuration_count} combinations, ${a.process_executions} process runs, status ${RN.esc(a.status)}</span></div>
        <div class="lp-actions"><a class="btn primary" href="/app?s=${id}#overview">Investigate in the app</a></div></div>
        <div id="lp-graph"></div></div>`;
      RN.drawLattice($('lp-graph'), a, {compact: true});
    } catch (e) { panel.innerHTML = '<p class="muted">Could not run: ' + RN.esc(e.message) + '</p>'; }
  };
  tabs.addEventListener('click', e => { const b = e.target.closest('.tab'); if (b) open(b.dataset.id); });
  open(builtin[0].id);
}
