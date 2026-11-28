'use strict';
/* Rootnote app. Every result on screen comes from running the scenario's real test command. */
const $ = id => document.getElementById(id);
const esc = RN.esc, fmt = RN.fmt;
RN.initTheme($('theme-toggle'));
const state = {scenarios: [], sc: null, cache: {}, draft: null, last: null, health: {}, page: 'overview', live: null};
let token = 0, toastTimer;

async function api(path, method = 'GET', body = null) {
  const res = await fetch('/api/' + path, {method, headers: {'Content-Type': 'application/json'}, body: body ? JSON.stringify(body) : null});
  let v = {}; try { v = await res.json(); } catch (_) {}
  if (!res.ok) throw new Error(v.error || 'Request failed (' + res.status + ')');
  return v;
}
function toast(msg, err = false) {
  const t = $('toast'); t.textContent = msg; t.classList.toggle('err', err); t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), err ? 6500 : 3200);
}
async function busy(btn, fn) {
  if (btn.classList.contains('busy')) return;
  btn.classList.add('busy'); btn.disabled = true;
  try { await fn(); } catch (e) { toast(e.message, true); } finally { btn.classList.remove('busy'); btn.disabled = false; }
}
const ICON = {ok: '<svg viewBox="0 0 12 12"><path d="M2 6.5l2.5 2.5L10 3.5"/></svg>', bad: '<svg viewBox="0 0 12 12"><path d="M3 3l6 6M9 3l-6 6"/></svg>', na: '<svg viewBox="0 0 12 12"><path d="M3 6h6"/></svg>'};
const head = (t, l) => `<div class="ph"><h1>${esc(t)}</h1><p>${esc(l)}</p></div>`;
const chips = (arr, cls = '') => arr.map(x => `<span class="chip ${cls}">${esc(x)}</span>`).join('');
const stagger = i => ` style="--i:${i}"`;

/* ---------- Scenario state ---------- */
function analysis() {
  const id = state.sc.id;
  return state.cache[id] || (state.cache[id] = api('scenarios/' + id + '/analyze').catch(e => { delete state.cache[id]; throw e; }));
}
function selectScenario(id, quiet) {
  const sc = state.scenarios.find(s => s.id === id) || state.scenarios[0];
  if (!sc) return;
  state.sc = sc; state.draft = {...sc.failing}; state.last = null;
  $('scenario-select').value = sc.id;
  const u = new URL(location.href); u.searchParams.set('s', sc.id); history.replaceState(null, '', u);
  document.title = sc.name + ' · Rootnote';
  if (!quiet) navigate(state.page);
}
async function loadScenarios(keep) {
  state.scenarios = (await api('scenarios')).scenarios;
  const sel = $('scenario-select');
  sel.innerHTML = state.scenarios.map(s => `<option value="${esc(s.id)}">${esc(s.name)}${s.builtin ? '' : ' (yours)'}</option>`).join('');
  const want = keep || new URL(location.href).searchParams.get('s');
  selectScenario(state.scenarios.some(s => s.id === want) ? want : state.scenarios[0].id, true);
}
$('scenario-select').addEventListener('change', e => selectScenario(e.target.value));

function failBanner(a) {
  if (a.status === 'verified_in_test_space') return '';
  let why = 'The results were not steady enough to prove anything.';
  if (a.healthy_result.ok !== true) why = 'The healthy settings did not pass, so there is nothing to compare against.';
  else if (a.failing_result.ok !== false) why = 'The failing settings did not fail, so the problem did not reproduce.';
  else if (!a.trials.every(t => t.stable)) why = 'Some combinations gave different answers on repeat runs.';
  return `<div class="panel sec" style="border-color:var(--warn);margin-bottom:16px"><div class="ph2"><h2>Inconclusive</h2><span class="tag">Needs attention</span></div><p class="note">${esc(why)} Check that your command prints one JSON line with an ok value and gives the same answer every time.</p></div>`;
}
const errBox = (e, hint) => `<div class="panel"><div class="ph2"><h2>That did not work</h2></div><p class="err" style="margin:0">${esc(e.message)}</p>${hint ? `<p class="note mt">${esc(hint)}</p>` : ''}</div>`;
async function inBody(scene, caption, promise, min) {
  const body = $('body');
  return RN.withLoader(body, scene, caption, promise, min);
}
function countTo(el, n) {
  const to = Number(n) || 0, from = Number(el.dataset.v || 0); el.dataset.v = to;
  if (RN.reduced || from === to) { el.textContent = to; return; }
  const t0 = performance.now();
  const tick = now => { const p = Math.min(1, (now - t0) / 600); el.textContent = Math.round(from + (to - from) * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}

/* ---------- Pages ---------- */
const pages = {};

pages.overview = async tok => {
  const sc = state.sc, view = $('view');
  view.innerHTML = head(sc.name, sc.description || 'Set the flags, run the test, and see which combinations break it.') + '<div id="body"></div>';
  let a;
  try { a = await inBody('scan', 'Running ' + sc.combinations + ' combinations', analysis(), 1000); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e, 'Open "Your tests" to check the command.'); return; }
  if (tok !== token) return;
  const minSizes = a.minimal_failure_signatures.map(s => s.length);
  const seen = (() => { try { return localStorage.getItem('rootnote-intro'); } catch (_) { return '1'; } })();
  $('body').innerHTML = failBanner(a) + (seen ? '' : `<div class="intro sec" id="intro"><h2>In plain words</h2><ol><li><b>Feature flags</b> are switches that turn parts of an app on or off.</li><li>Something broke after some switches were flipped. Rootnote <b>flips them in every combination</b> and runs your test each time.</li><li>It then tells you <b>which switches cause the failure</b> and which single change fixes it.</li></ol><div class="row"><button class="btn primary" id="intro-ok" type="button">Got it</button></div></div>`) + `
    <div class="grid2 wide sec">
      <div class="panel"><div class="ph2"><h2>Flags</h2><span class="note" id="board-state"></span></div><div id="board"></div>
        <div class="row mt"><button class="btn primary" id="run-draft" type="button">Run test</button><button class="btn" id="use-healthy" type="button">Healthy settings</button><button class="btn" id="use-failing" type="button">Failing settings</button></div></div>
      <div class="panel"><div class="ph2"><h2>Result</h2><span class="tag" id="r-tag">Not run</span></div><div id="result"></div></div>
    </div>
    <dl class="stats sec">
      <div class="stat"><dt>Combinations tested</dt><dd data-n="${a.configuration_count}">0</dd></div>
      <div class="stat"><dt>Test runs</dt><dd data-n="${a.process_executions}">0</dd></div>
      <div class="stat"><dt>${a.minimal_failure_signatures.length > 1 ? 'Separate causes' : 'Flags in the cause'}</dt><dd data-n="${a.minimal_failure_signatures.length > 1 ? a.minimal_failure_signatures.length : (minSizes[0] || 0)}">0</dd></div>
      <div class="stat"><dt>Verified fixes</dt><dd data-n="${a.minimum_repairs.length}">0</dd></div>
    </dl>
    <div class="panel sec"><div class="ph2"><h2>Every combination</h2><button class="btn sm" data-go="combos" type="button">Open full graph</button></div><div id="mini"></div></div>`;
  const io = $('intro-ok'); if (io) io.onclick = () => { try { localStorage.setItem('rootnote-intro', '1'); } catch (_) {} $('intro').remove(); };
  view.querySelectorAll('.stat dd').forEach(d => countTo(d, d.dataset.n));
  RN.drawLattice($('mini'), a, {compact: true});
  renderBoard(); renderResult();
  $('use-healthy').onclick = () => { state.draft = {...sc.healthy}; renderBoard(); };
  $('use-failing').onclick = () => { state.draft = {...sc.failing}; renderBoard(); };
  $('run-draft').onclick = e => busy(e.currentTarget, runDraft);
  if (!state.last) { try { await runDraft(); } catch (e) { toast(e.message, true); } }
};
function renderBoard() {
  const sc = state.sc, host = $('board'); if (!host) return;
  const base = state.last ? state.last.flags : sc.failing;
  host.innerHTML = sc.flags.map(k => {
    const opts = [sc.healthy[k], sc.failing[k]].filter((v, i, arr) => arr.indexOf(v) === i);
    const seg = opts.map(o => `<button type="button" data-f="${esc(k)}" data-i="${[sc.healthy[k], sc.failing[k]].indexOf(o)}" aria-pressed="${state.draft[k] === o}">${esc(fmt(o))}</button>`).join('');
    return `<div class="frow${state.draft[k] !== base[k] ? ' edited' : ''}"><span class="fname">${esc(k)}</span><div class="seg" role="group" aria-label="${esc(k)}">${seg}</div><span class="fnote">${esc(sc.notes[k] || '')}</span></div>`;
  }).join('');
  host.onclick = e => {
    const b = e.target.closest('button[data-f]'); if (!b) return;
    state.draft[b.dataset.f] = +b.dataset.i === 0 ? sc.healthy[b.dataset.f] : sc.failing[b.dataset.f]; renderBoard();
  };
  const dirty = state.last && sc.flags.some(k => state.draft[k] !== state.last.flags[k]);
  $('board-state').textContent = dirty ? 'Edited, run to see the result' : state.last ? 'Matches the last run' : '';
}
async function runDraft() {
  const r = await api('scenarios/' + state.sc.id + '/run', 'POST', {flags: state.draft});
  state.last = r; renderBoard(); renderResult(true);
}
function renderResult() {
  const host = $('result'); if (!host) return;
  const r = state.last;
  if (!r) { host.innerHTML = '<p class="note">Running the test with the failing settings.</p>'; return; }
  $('r-tag').textContent = r.valid ? (r.ok ? 'Passing' : 'Failing') : 'Test error'; $('r-tag').className = 'tag ' + (r.valid && r.ok ? 'ok' : 'bad');
  host.innerHTML = `<div class="result"><div class="rcode ${r.ok ? 'ok' : 'bad'}">${esc(r.code)}</div><p class="rmsg">${esc(r.message || 'The test returned no message.')}</p>
    <div class="chips" style="display:flex;gap:6px;flex-wrap:wrap">${state.sc.flags.map(k => `<span class="chip">${esc(k)}=${esc(fmt(r.flags[k]))}</span>`).join('')}</div>
    <p class="note">Ran just now with <code>${esc(state.sc.command.join(' '))}</code></p></div>`;
}

pages.reproduce = async tok => {
  const sc = state.sc, view = $('view');
  view.innerHTML = head('Reproduce it', 'Run the healthy settings and the failing settings three times each. A real bug fails the same way every time.') + '<div id="body"></div>';
  const runs = {healthy: [], failing: []};
  const work = (async () => { for (let i = 0; i < 3; i++) { runs.healthy.push(await api('scenarios/' + sc.id + '/run', 'POST', {flags: sc.healthy})); runs.failing.push(await api('scenarios/' + sc.id + '/run', 'POST', {flags: sc.failing})); } })();
  try { await inBody('scan', 'Running six test runs', work, 900); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  const okH = runs.healthy.every(r => r.valid && r.ok), sameF = runs.failing.every(r => r.valid && !r.ok && r.code === runs.failing[0].code);
  const col = (title, arr, flags) => `<div class="panel"><div class="ph2"><h2>${title}</h2><span class="tag ${arr[0].ok ? 'ok' : 'bad'}">${esc(arr[0].code)}</span></div>
    <div class="dots">${arr.map(r => `<i class="${r.ok ? 'ok' : 'bad'}"></i>`).join('')}<span>${arr.filter(r => r.ok).length} passed, ${arr.filter(r => !r.ok).length} failed</span></div>
    <p class="rmsg mt">${esc(arr[0].message)}</p><div class="row mt">${state.sc.flags.map(k => `<span class="chip">${esc(k)}=${esc(fmt(flags[k]))}</span>`).join('')}</div></div>`;
  $('body').innerHTML = `<div class="panel sec" style="margin-bottom:16px"><div class="ph2"><h2>${okH && sameF ? 'Reproduced 3 of 3' : 'Not reproduced reliably'}</h2><button class="btn sm" id="again" type="button">Run again</button></div>
    <p class="note">${okH && sameF ? 'The healthy settings pass every time and the failing settings fail with the same code every time, so this is a real, repeatable difference.' : 'The healthy settings should always pass and the failing settings should always fail the same way. They did not, so the test may depend on something other than these flags.'}</p></div>
    <div class="grid2 sec">${col('Healthy settings', runs.healthy, sc.healthy)}${col('Failing settings', runs.failing, sc.failing)}</div>`;
  $('again').onclick = () => navigate('reproduce');
};

pages.changed = async tok => {
  const sc = state.sc, view = $('view');
  view.innerHTML = head('What changed', 'The flags that differ between the working and broken settings, and the smallest set that is enough to break it.') + '<div id="body"></div>';
  let a; try { a = await inBody('diff', 'Comparing settings', analysis(), 800); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  const sigs = a.minimal_failure_signatures;
  $('body').innerHTML = failBanner(a) + `<div class="grid2 sec"><div class="panel"><div class="ph2"><h2>Healthy against failing</h2><span class="tag">${a.changed_flags.length} of ${sc.flags.length} differ</span></div><div class="scroll"><table class="tbl"><thead><tr><th>Flag</th><th>Healthy</th><th>Failing</th></tr></thead><tbody>${sc.flags.map(k => { const d = sc.healthy[k] !== sc.failing[k]; return `<tr class="${d ? 'diff' : ''}"><td>${esc(k)}</td><td>${esc(fmt(sc.healthy[k]))}</td><td class="${d ? 'f' : ''}">${esc(fmt(sc.failing[k]))}</td></tr>`; }).join('')}</tbody></table></div></div>
    <div class="panel"><div class="ph2"><h2>Smallest cause${sigs.length > 1 ? 's' : ''}</h2></div>
    ${sigs.length ? sigs.map(s => `<div class="row" style="margin-bottom:8px">${chips(s, 'fail')}</div>`).join('') + `<p class="note">${sigs.length > 1 ? 'Each of these sets is enough to cause the failure on its own. Fixing one is not enough; you need to break all of them.' : sigs[0].length === 1 ? 'A single flag is enough to cause the failure.' : 'All of these flags must be changed together. Changing any one alone does not break it.'}</p>` : '<p class="note">No combination reproduced the failure.</p>'}
    </div></div>
    <div class="panel sec"><div class="ph2"><h2>Remove one flag at a time</h2></div><div class="lines">${a.minimality_witnesses.map((w, wi) => w.removals.map((r, i) => `<div class="line"${stagger(i + wi)}><span class="mk ${r.heals ? 'ok' : 'bad'}">${r.heals ? ICON.ok : ICON.bad}</span><div><b>Without ${esc(r.flag)}</b><span class="d">${r.heals ? 'The test passes again, so ' + esc(r.flag) + ' is necessary.' : 'It still fails, so this set is not minimal.'}</span></div></div>`).join('')).join('') || '<p class="note">Nothing to test.</p>'}</div></div>`;
};

pages.combos = async tok => {
  const view = $('view');
  view.innerHTML = head('All combinations', 'Each dot is one way of mixing the changed flags, from none changed on the left to all changed on the right. Red failed, green passed.') + '<div id="body"></div>';
  let a; try { a = await inBody('lattice', 'Building the graph', analysis(), 1100); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  $('body').innerHTML = failBanner(a) + `<div class="panel sec"><div class="ph2"><h2>Combination graph</h2><span class="tag">${a.configuration_count} tested</span></div><div id="lat"></div>
    <div class="row mt" style="gap:16px;font-size:12px;color:var(--muted)"><span><i class="sw" style="background:var(--pass)"></i>Passes</span><span><i class="sw" style="background:var(--fail)"></i>Fails</span><span><i class="sw" style="background:var(--accent)"></i>Orange line: adding this flag tips it over</span></div>
    <div class="sel-info" id="sel">Hover or focus a dot to see its settings and result.</div></div>
    <div class="grid2 sec"><div class="panel"><div class="ph2"><h2>Failures by flags changed</h2></div><div id="bars"></div></div>
    <div class="panel"><div class="ph2"><h2>Every run</h2><span class="note">${a.trials.length} rows</span></div><div class="scroll" style="max-height:300px;overflow:auto"><table class="tbl"><thead><tr><th>Changed</th><th>Result</th></tr></thead><tbody>${a.trials.map(t => `<tr><td>${esc(t.changes.join(' + ') || 'none (healthy)')}</td><td style="color:${t.failed ? 'var(--fail)' : 'var(--pass)'}">${esc(t.result)}</td></tr>`).join('')}</tbody></table></div></div></div>`;
  RN.drawLattice($('lat'), a, {onSelect: (t, m) => { if (!t) return; $('sel').innerHTML = `<b>${esc(t.changes.join(' + ') || 'Healthy settings')}</b> gave <b>${esc(t.result)}</b>${t.stable ? '' : ' (unsteady)'}`; }});
  RN.drawBars($('bars'), a);
};

pages.verify = async tok => {
  const view = $('view');
  view.innerHTML = head('Double-check', 'Rootnote tries to prove itself wrong. Every check below is read from the real runs, not assumed.') + '<div id="body"></div>';
  let a; try { a = await inBody('check', 'Checking the evidence', analysis(), 1100); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  const checks = [
    ['The failure repeats', a.failing_result.stable && a.failing_result.ok === false, a.failing_result.stable ? 'Every repeat of the failing settings returned ' + a.failing_result.code + '.' : 'Repeat runs of the failing settings disagreed.'],
    ['The healthy settings pass', a.healthy_result.stable && a.healthy_result.ok === true, a.healthy_result.ok === true ? 'Every repeat returned ' + a.healthy_result.code + '.' : 'The healthy settings did not pass.'],
    ['Every combination gave a steady answer', a.trials.every(t => t.stable), a.trials.filter(t => !t.stable).length + ' of ' + a.trials.length + ' combinations were unsteady.'],
    ['Each cause cannot be made smaller', a.minimality_witnesses.length > 0 && a.minimality_witnesses.every(w => w.minimality_checked), 'Removing any single flag from a cause made the test pass.'],
    ['Each fix passes when retested', a.minimum_repairs.length > 0, a.minimum_repairs.length + ' fix' + (a.minimum_repairs.length === 1 ? '' : 'es') + ' retested by running the real test.']
  ];
  const all = a.status === 'verified_in_test_space';
  $('body').innerHTML = `<div class="panel sec"><div class="ph2"><h2>${all ? 'Verified for these settings' : 'Inconclusive'}</h2><span class="tag ${all ? 'ok' : 'bad'}">${all ? 'Verified' : 'Needs attention'}</span></div>
    <div class="lines">${checks.map((c, i) => `<div class="line"${stagger(i)}><span class="mk ${c[1] ? 'ok' : 'bad'}">${c[1] ? ICON.ok : ICON.bad}</span><div><b>${esc(c[0])}</b><span class="d">${esc(c[2])}</span></div></div>`).join('')}</div></div>
    <div class="panel sec"><div class="ph2"><h2>What this does not prove</h2></div><ul class="note" style="margin:0;padding-left:18px;display:grid;gap:6px">${a.limitations.map(l => `<li>${esc(l)}</li>`).join('')}</ul><p class="note mt">Fingerprint of this run: <code>${esc(a.receipt_sha256.slice(0, 16))}</code></p></div>`;
};

function flagCommand(c) {
  if (typeof c.to === 'boolean') return `flagsmith flag update ${c.flag} ${c.to ? '--enable' : '--disable'} --no-input --json`;
  return `# Set ${c.flag} to ${c.to} in your flag manager`;
}
pages.fix = async tok => {
  const sc = state.sc, view = $('view');
  view.innerHTML = head('Fix it', 'Every repair below was retested by running your real test with the change applied.') + '<div id="body"></div>';
  let a; try { a = await inBody('terminal', 'Retesting every repair', analysis(), 1000); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  $('body').innerHTML = failBanner(a) + `<div class="panel sec"><div class="ph2"><h2>${a.minimum_repairs.length} verified fix${a.minimum_repairs.length === 1 ? '' : 'es'}</h2><a class="btn sm" id="dl-test" href="/api/scenarios/${esc(sc.id)}/regression-test">Download regression test</a></div>
    ${a.minimum_repairs.map((r, i) => `<div class="fixcard" style="--i:${i}"><h3>${r.changes.map(c => esc(c.flag) + ': ' + esc(fmt(c.from)) + ' to ' + esc(fmt(c.to))).join(' and ')}</h3>
      <span class="chip pass">Retest: ${esc(r.result)}</span>
      <code class="cmd">${r.changes.map(c => esc(flagCommand(c))).join('\n')}</code>
      <div class="row"><button class="btn sm" data-copy="${i}" type="button">Copy command</button><button class="btn sm" data-retest="${i}" type="button">Retest now</button></div><div class="retest" id="rt-${i}"></div></div>`).join('') || '<p class="note">No repair was found. The failure may need a change outside these flags.</p>'}
    <p class="note mt">Commands are suggestions and are never run for you. The regression test starts your command for the failing, healthy and repaired settings and fails if any of them changes.</p></div>`;
  $('body').querySelectorAll('[data-copy]').forEach(b => b.onclick = () => RN.copy(b, a.minimum_repairs[+b.dataset.copy].changes.map(flagCommand).join('\n')));
  $('body').querySelectorAll('[data-retest]').forEach(b => b.onclick = () => busy(b, async () => {
    const i = +b.dataset.retest, r = await api('scenarios/' + sc.id + '/run', 'POST', {flags: a.minimum_repairs[i].flags});
    $('rt-' + i).innerHTML = `<span style="color:${r.ok ? 'var(--pass)' : 'var(--fail)'}">Just ran: ${esc(r.code)}</span> <span class="muted">${esc(r.message)}</span>`;
  }));
};

/* Your tests: list, add, delete */
const EXAMPLES = {
  wrap: {name: 'My pytest suite', description: 'Wraps an existing test command', command: 'python3 scenarios/apps/rootnote_wrap.py -- pytest -x tests/test_checkout.py', flags: [['new_checkout', 'off', 'on'], ['payment_route', 'stable', 'beta']]},
  json: {name: 'My service smoke test', description: 'A script that prints one JSON line', command: 'python3 my_check.py', flags: [['feature_a', 'off', 'on'], ['feature_b', 'off', 'on'], ['timeout_ms', '500', '50']]}
};
pages.scenarios = async tok => {
  const view = $('view'), h = state.health;
  view.innerHTML = head('Your tests', 'A scenario is an app, a test command and the flags that matter. Pick one of ours or add your own, then every page investigates it.') +
    `<div class="panel sec"><div class="ph2"><h2>Scenarios</h2><span class="note">${state.scenarios.length} available</span></div><div id="scn-list"></div></div>
     <div class="panel sec"><div class="ph2"><h2>Add your own</h2><div class="row"><button class="btn sm" data-ex="wrap" type="button">Example: wrap pytest</button><button class="btn sm" data-ex="json" type="button">Example: JSON script</button></div></div>
     ${h.custom_commands ? `<form id="scn-form" novalidate>
       <div class="fld"><span>Name</span><input type="text" id="f-name" maxlength="80" placeholder="Checkout returns 502"></div>
       <div class="fld"><span>What goes wrong (optional)</span><input type="text" id="f-desc" maxlength="300"></div>
       <div class="fld"><span>Test command</span><input type="text" class="mono-in" id="f-cmd" placeholder="pytest -x tests/test_checkout.py"><span class="note">Runs from the Rootnote folder, once per combination. It must print one JSON line like {"ok": false, "code": "502"}, or be wrapped so exit code 0 means pass. It reads flags from the ROOTNOTE_FLAGS_JSON environment variable.</span></div>
       <div class="fld detect"><span>Find the flags automatically (optional)</span>
         <div class="detbox"><p class="note">Fill in the table below for you. You can still edit, add or remove every row afterwards.</p>
           <div class="detrow"><input type="text" class="mono-in" id="d-h" placeholder="customer that works" aria-label="Customer that works"><input type="text" class="mono-in" id="d-f" placeholder="customer that fails" aria-label="Customer that fails"><button class="btn" id="det-fs" type="button">Detect from Flagsmith</button></div>
           <div class="detrow"><input type="text" class="mono-in" id="d-path" placeholder="/path/to/your/app/source" aria-label="Folder with your source code"><button class="btn" id="det-code" type="button">Detect from my code</button></div>
           <p class="note" id="det-note" role="status"></p></div></div>
       <div class="fld"><span>Flags (up to 8)</span><div class="frows" id="f-flags"><div class="frm head"><span>Name</span><span>Healthy value</span><span>Failing value</span><span></span></div></div><div class="row"><button class="btn sm" id="add-flag" type="button">Add a flag</button></div></div>
       <div class="row"><button class="btn primary" id="save-scn" type="submit">Save and investigate</button></div><p class="err" id="f-err" role="alert"></p></form>` : '<p class="note">Adding commands is switched off on this server. Set <code>ROOTNOTE_ALLOW_CUSTOM=1</code> to turn it on. Only do this on a server you trust, because the command runs on that machine.</p>'}</div>`;
  renderScenarioList();
  if (!h.custom_commands) return;
  const rows = $('f-flags');
  const addRow = (n = '', hv = '', fv = '') => { const d = document.createElement('div'); d.className = 'frm'; d.innerHTML = `<input type="text" class="mono-in" placeholder="flag_name" value="${esc(n)}" aria-label="Flag name"><input type="text" class="mono-in" placeholder="off" value="${esc(hv)}" aria-label="Healthy value"><input type="text" class="mono-in" placeholder="on" value="${esc(fv)}" aria-label="Failing value"><button class="btn quiet sm" type="button" aria-label="Remove flag">Remove</button>`; d.querySelector('button').onclick = () => d.remove(); rows.appendChild(d); };
  addRow(); addRow();
  $('add-flag').onclick = () => { if (rows.querySelectorAll('.frm:not(.head)').length < 8) addRow(); else toast('Eight flags is the limit.', true); };
  const fill = list => { rows.querySelectorAll('.frm:not(.head)').forEach(r => r.remove()); list.forEach(f => addRow(f.name, fmt(f.healthy), fmt(f.failing))); if (!list.length) addRow(); };
  $('det-fs').onclick = e => busy(e.currentTarget, async () => {
    $('det-note').textContent = '';
    const r = await api('detect/flagsmith', 'POST', {healthy_identity: $('d-h').value, failing_identity: $('d-f').value});
    fill(r.flags); $('det-note').textContent = 'Found ' + r.total_in_flagsmith + ' flags in Flagsmith. ' + r.note + ' Differing flags are listed first.';
    toast('Filled in ' + r.flags.length + ' flags from Flagsmith. Edit them if you like.');
  });
  $('det-code').onclick = e => busy(e.currentTarget, async () => {
    $('det-note').textContent = '';
    const r = await api('detect/code', 'POST', {path: $('d-path').value});
    fill(r.flags);
    $('det-note').textContent = r.found ? 'Scanned ' + r.scanned_files + ' files and found ' + r.found + ' flag names. ' + r.note : 'Scanned ' + r.scanned_files + ' files and found no flag checks. Add flags by hand below.';
    toast(r.found ? 'Filled in ' + r.flags.length + ' flags from your code. Check the values.' : 'No flags found in that folder.', !r.found);
  });
  view.querySelectorAll('[data-ex]').forEach(b => b.onclick = () => { const x = EXAMPLES[b.dataset.ex]; $('f-name').value = x.name; $('f-desc').value = x.description; $('f-cmd').value = x.command; rows.querySelectorAll('.frm:not(.head)').forEach(r => r.remove()); x.flags.forEach(f => addRow(...f)); });
  $('scn-form').onsubmit = ev => { ev.preventDefault(); busy($('save-scn'), async () => {
    $('f-err').textContent = '';
    const flags = [...rows.querySelectorAll('.frm:not(.head)')].map(r => { const i = r.querySelectorAll('input'); return {name: i[0].value, healthy: i[1].value, failing: i[2].value}; }).filter(f => f.name.trim());
    try {
      const saved = await api('scenarios', 'POST', {name: $('f-name').value, description: $('f-desc').value, command: $('f-cmd').value, flags});
      state.cache[saved.id] && delete state.cache[saved.id];
      await loadScenarios(saved.id); toast('Saved. Running every combination now.'); navigate('overview');
    } catch (e) { $('f-err').textContent = e.message; throw e; }
  }); };
};
function renderScenarioList() {
  $('scn-list').innerHTML = state.scenarios.map(s => `<div class="scn${s.id === state.sc.id ? ' cur' : ''}"><h3>${esc(s.name)} <span class="tag">${s.builtin ? 'Built in' : 'Yours'}</span></h3>
    <div class="row"><button class="btn sm" data-use="${esc(s.id)}" type="button">Investigate</button>${s.builtin ? '' : `<button class="btn quiet sm" data-del="${esc(s.id)}" type="button">Delete</button>`}</div>
    <p class="note" style="grid-column:1/-1">${esc(s.description)}</p><div class="meta">${s.flags.length} flags, ${s.combinations} combinations · ${esc(s.command.join(' '))}</div></div>`).join('');
  $('scn-list').onclick = e => {
    const u = e.target.closest('[data-use]'), d = e.target.closest('[data-del]');
    if (u) { selectScenario(u.dataset.use, true); navigate('overview'); }
    if (d) busy(d, async () => { await api('scenarios/' + d.dataset.del + '/delete', 'POST', {}); delete state.cache[d.dataset.del]; await loadScenarios(state.scenarios.find(s => s.id !== d.dataset.del)?.id); toast('Deleted.'); renderScenarioList(); });
  };
}

pages.flagsmith = async tok => {
  const h = state.health, sc = state.sc, view = $('view'), fsx = h.flagsmith || {};
  try { state.health = await api('health'); updateChip(); } catch (_) {}
  view.innerHTML = head('Flagsmith', 'Use real flag values from a self-hosted Flagsmith. Compare a customer who works with one who does not, and Rootnote finds the flags responsible.') +
    `<div class="grid2 sec"><div class="panel"><div class="ph2"><h2>Compare two customers</h2></div>
      <form id="fs-form"><div class="fld"><span>Customer that works (identity)</span><input type="text" id="fs-h" value="${esc(sc.id)}-healthy"></div>
      <div class="fld"><span>Customer that fails (identity)</span><input type="text" id="fs-f" value="${esc(sc.id)}-failing"></div>
      <p class="note">Uses the scenario <b>${esc(sc.name)}</b>. Rootnote reads each customer's flag values from Flagsmith (read only), then runs your test on both sets of values.</p>
      <div class="row mt"><button class="btn primary" id="fs-run" type="submit">Compare in Flagsmith</button></div></form><p class="err" id="fs-err" role="alert"></p></div>
    <div class="panel"><div class="ph2"><h2>Connection</h2><span class="tag ${fsx.reachable && fsx.configured ? 'ok' : ''}">${fsx.reachable && fsx.configured ? 'Connected' : fsx.reachable ? 'Running, no key' : 'Not running'}</span></div>
      <dl class="stats" style="grid-template-columns:1fr;margin-bottom:12px"><div class="stat" style="padding:10px 14px"><dt>Flagsmith server</dt><dd style="font-size:16px;font-family:var(--sans);font-weight:500">${fsx.reachable ? 'Reachable at ' + esc(fsx.base || '') : 'Not reachable'}</dd></div><div class="stat" style="padding:10px 14px"><dt>Environment key</dt><dd style="font-size:16px;font-family:var(--sans);font-weight:500">${fsx.configured ? 'Set on this server' : 'Not set'}</dd></div><div class="stat" style="padding:10px 14px"><dt>Writes to Flagsmith</dt><dd style="font-size:15px;font-family:var(--sans);font-weight:500">${h.live_writes_enabled ? 'Enabled' : 'Off, read only'}</dd></div></dl>
      <div class="code"><button class="btn sm copy" id="copy-fs" type="button">Copy</button><pre id="fs-cmd">docker compose -f docker-compose.flagsmith.yml up -d
python3 scripts/seed_flagsmith.py ${esc(sc.id)}
set -a; . ./.env.flagsmith; set +a
python3 server.py</pre></div>
      <p class="note mt">Hosting guide: <a href="https://docs.flagsmith.com/deployment-self-hosting/hosting-guides/docker" target="_blank" rel="noreferrer">docs.flagsmith.com</a></p></div></div>
    <div id="fs-out"></div>`;
  $('copy-fs').onclick = e => RN.copy(e.currentTarget, $('fs-cmd').textContent);
  if (new URL(location.href).searchParams.get('run') === '1') setTimeout(() => $('fs-form').requestSubmit(), 200);
  $('fs-form').onsubmit = ev => { ev.preventDefault(); busy($('fs-run'), async () => {
    $('fs-err').textContent = '';
    const out = $('fs-out'); out.innerHTML = '';
    try {
      const p = api('scenarios/' + sc.id + '/analyze', 'POST', {healthy_identity: $('fs-h').value, failing_identity: $('fs-f').value});
      out.innerHTML = '<div class="panel" id="fs-body"></div>';
      const a = await RN.withLoader($('fs-body'), 'plug', 'Reading flags from Flagsmith', p, 1000);
      $('fs-body').innerHTML = `<div class="ph2"><h2>Result for these two customers</h2><span class="tag ${a.status === 'verified_in_test_space' ? 'ok' : 'bad'}">${a.status === 'verified_in_test_space' ? 'Verified' : 'Inconclusive'}</span></div>
        <div class="scroll" style="margin-bottom:12px"><table class="tbl"><thead><tr><th>Flag (read from Flagsmith)</th><th>${esc($('fs-h').value)}</th><th>${esc($('fs-f').value)}</th></tr></thead><tbody>${Object.keys(a.healthy).map(k => { const d = a.healthy[k] !== a.failing[k]; return `<tr class="${d ? 'diff' : ''}"><td>${esc(k)}</td><td>${esc(fmt(a.healthy[k]))}</td><td class="${d ? 'f' : ''}">${esc(fmt(a.failing[k]))}</td></tr>`; }).join('')}</tbody></table></div>
        <div class="row" style="margin-bottom:10px">${a.minimal_failure_signatures.map(s => chips(s, 'fail')).join('') || '<span class="note">No cause found</span>'}</div>
        <p class="note">Changed flags: ${esc(a.changed_flags.join(', ') || 'none')} · ${a.configuration_count} combinations · fixes: ${a.minimum_repairs.map(r => r.changes.map(c => c.flag + ' to ' + fmt(c.to)).join(' and ')).join('; ') || 'none'}</p><div id="fs-lat" class="mt"></div>`;
      RN.drawLattice($('fs-lat'), a, {compact: true});
    } catch (e) { out.innerHTML = ''; $('fs-err').textContent = e.message; throw e; }
  }); };
};

pages.report = async tok => {
  const sc = state.sc, view = $('view');
  view.innerHTML = head('Report', 'Everything Rootnote found, ready to attach to a ticket or keep as evidence.') + '<div id="body"></div>';
  let a; try { a = await inBody('check', 'Preparing the report', analysis(), 800); } catch (e) { if (tok === token) $('body').innerHTML = errBox(e); return; }
  if (tok !== token) return;
  const summary = `Scenario: ${sc.name}\nStatus: ${a.status}\nSmallest cause: ${a.minimal_failure_signatures.map(s => s.join(' + ')).join(' | ') || 'none'}\nVerified fixes: ${a.minimum_repairs.map(r => r.changes.map(c => c.flag + ' ' + fmt(c.from) + ' to ' + fmt(c.to)).join(' and ')).join('; ') || 'none'}\nCombinations: ${a.configuration_count}, test runs: ${a.process_executions}\nFingerprint: ${a.receipt_sha256}`;
  const json = JSON.stringify(a, null, 2);
  $('body').innerHTML = `<div class="grid2 wide sec"><div class="panel"><div class="ph2"><h2>Summary</h2><div class="row"><button class="btn sm" id="cp-sum" type="button">Copy</button><button class="btn sm" id="dl-json" type="button">Download JSON</button></div></div><pre class="code" style="white-space:pre-wrap">${esc(summary)}</pre>
    <p class="note mt">Share this on GitHub: <a href="${RN.REPO}/issues/new?template=bug.yml&title=${encodeURIComponent('Result: ' + sc.name)}&what=${encodeURIComponent(summary)}" target="_blank" rel="noreferrer">open a prefilled issue</a></p></div>
    <div class="panel"><div class="ph2"><h2>Provenance</h2></div><div class="lines">${[['Scenario', sc.name], ['Command', sc.command.join(' ')], ['Repeats per combination', sc.repeats], ['Timeout per run', sc.timeout_seconds + ' s'], ['Fingerprint', a.receipt_sha256.slice(0, 20)]].map(x => `<div class="line" style="grid-template-columns:130px minmax(0,1fr)"><b style="font-weight:500;color:var(--muted)">${esc(x[0])}</b><span style="font:12.5px var(--mono);overflow-wrap:anywhere">${esc(x[1])}</span></div>`).join('')}</div></div></div>
    <div class="panel sec"><div class="ph2"><h2>Full record</h2></div><pre class="code" style="max-height:380px;overflow:auto">${esc(json)}</pre></div>`;
  $('cp-sum').onclick = e => RN.copy(e.currentTarget, summary);
  $('dl-json').onclick = () => { const b = new Blob([json], {type: 'application/json'}), l = document.createElement('a'); l.href = URL.createObjectURL(b); l.download = 'rootnote-' + sc.id + '.json'; l.click(); setTimeout(() => URL.revokeObjectURL(l.href), 2000); };
};

pages.contribute = async tok => {
  const sc = state.sc, view = $('view');
  const scnJson = JSON.stringify({schema_version: 1, name: sc.name, description: sc.description, command: sc.command, healthy: sc.healthy, failing: sc.failing}, null, 2);
  const shareUrl = `${RN.REPO}/issues/new?template=scenario.yml&title=${encodeURIComponent('Scenario: ' + sc.name)}&scenario=${encodeURIComponent(scnJson)}`;
  view.innerHTML = head('Contribute', 'Rootnote is open source. The most useful thing you can add is a new scenario, a real failure that involves more than one flag.') +
    `<div class="cards3 sec"><a class="card" href="${shareUrl}" target="_blank" rel="noreferrer"><h3>Share this scenario</h3><p>Opens a GitHub issue with <b>${esc(sc.name)}</b> already filled in, so it can become a built-in example.</p><span class="more">Open on GitHub</span></a>
      <a class="card" href="${RN.REPO}/issues/new?template=bug.yml" target="_blank" rel="noreferrer"><h3>Report a bug</h3><p>A wrong answer, a crash or a confusing screen. Tell us what you ran.</p><span class="more">Open an issue</span></a>
      <a class="card" href="${RN.REPO}/blob/main/CONTRIBUTING.md" target="_blank" rel="noreferrer"><h3>Send a pull request</h3><p>Read the short guide, then fork and open a pull request.</p><span class="more">Read the guide</span></a></div>
    <div class="grid2 sec" style="margin-top:16px"><div class="panel"><div class="ph2"><h2>Run it locally</h2></div><div class="code"><button class="btn sm copy" id="cp-dev" type="button">Copy</button><pre id="dev">git clone ${RN.REPO}
cd rootnote
python3 server.py              # app on http://localhost:8765
python3 -m unittest discover -s tests   # 58 tests</pre></div></div>
      <div class="panel"><div class="ph2"><h2>Where things live</h2></div><div class="lines">${[['scenarios/', 'Add a JSON file and an example app here'], ['adapter.py', 'The engine that tests every combination'], ['scenarios.py', 'Loads, saves and runs scenarios'], ['web/', 'This interface']].map(x => `<div class="line" style="grid-template-columns:120px minmax(0,1fr)"><b style="font:500 12.5px var(--mono)">${x[0]}</b><span class="d">${x[1]}</span></div>`).join('')}</div></div></div>`;
  $('cp-dev').onclick = e => RN.copy(e.currentTarget, $('dev').textContent.replace(/ +#.*$/gm, ''));
};

function updateChip() {
  const f = (state.health || {}).flagsmith || {}, c = $('fs-chip');
  c.className = 'fs-chip ' + (f.reachable && f.configured ? 'on' : f.reachable || f.configured ? 'warn' : '');
  $('fs-chip-t').textContent = f.reachable && f.configured ? 'Flagsmith connected' : f.reachable ? 'Flagsmith running, no key' : 'Flagsmith not connected';
}
const ORDER = ['overview', 'reproduce', 'changed', 'combos', 'verify', 'fix', 'report'];
const NEXT_WHY = {reproduce: 'Check the failure is repeatable', changed: 'See which flags differ', combos: 'See every combination', verify: 'Try to prove it wrong', fix: 'Get the verified fix', report: 'Save the evidence'};
function appendNext(page) {
  const i = ORDER.indexOf(page); if (i < 0 || i === ORDER.length - 1) return;
  const n = ORDER[i + 1], v = $('view'); if (v.querySelector('.next')) return;
  v.insertAdjacentHTML('beforeend', `<div class="next"><div class="lbl">Next step<b>${esc(TITLES[n])}</b><span>${esc(NEXT_WHY[n])}</span></div><button class="btn primary" data-go="${n}" type="button">Continue</button></div>`);
}
/* ---------- Navigation ---------- */
const TITLES = {overview: 'Overview', reproduce: 'Reproduce', changed: 'What changed', combos: 'All combinations', verify: 'Double-check', fix: 'Fix it', scenarios: 'Your tests', flagsmith: 'Flagsmith', report: 'Report', contribute: 'Contribute'};
async function navigate(page, fromHash) {
  if (!pages[page]) page = 'overview';
  state.page = page;
  document.querySelectorAll('.nv').forEach(n => { if (n.dataset.page === page) { n.setAttribute('aria-current', 'page'); n.scrollIntoView({inline: 'center', block: 'nearest'}); } else n.removeAttribute('aria-current'); });
  if (!fromHash && location.hash !== '#' + page) history.replaceState(null, '', location.pathname + location.search + '#' + page);
  window.scrollTo({top: 0});
  const tok = ++token;
  try { await pages[page](tok); if (tok === token) appendNext(page); } catch (e) { if (tok === token) $('view').innerHTML = errBox(e); }
}
document.getElementById('side').addEventListener('click', e => { const b = e.target.closest('.nv'); if (b) navigate(b.dataset.page); });
document.getElementById('view').addEventListener('click', e => { const g = e.target.closest('[data-go]'); if (g) navigate(g.dataset.go); });
window.addEventListener('hashchange', () => navigate(location.hash.slice(1), true));

(async function init() {
  try {
    state.health = await api('health'); updateChip();
    await loadScenarios();
  } catch (e) {
    $('view').innerHTML = errBox(e, 'Start the server with: python3 server.py');
    return;
  }
  navigate(location.hash.slice(1) || 'overview', true);
})();
