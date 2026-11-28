'use strict';
/* Rootnote UI. Every number and result shown here comes from the server's engine. */
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const SHORT = {checkout_v2:'v2', payment_route:'route', fraud_guard:'guard', retry_enabled:'retry'};
const OPTS = {checkout_v2:[false,true], payment_route:['stable','beta'], fraud_guard:[false,true], retry_enabled:[false,true]};
const NOTE = {
  checkout_v2:'Use the new checkout flow',
  payment_route:'Which payment path takes the order',
  fraud_guard:'Screen the order before dispatch',
  retry_enabled:'Retry a rejected payment once'
};
const fmt = v => v === true ? 'on' : v === false ? 'off' : String(v);
const state = {last:null, draft:null, plan:null, approved:false, health:null, busy:false};

async function api(path, method = 'GET', body = null) {
  const res = await fetch('/api/' + path, {method, headers:{'Content-Type':'application/json'}, body: body ? JSON.stringify(body) : null});
  let v = {};
  try { v = await res.json(); } catch (_) {}
  if (!res.ok) throw new Error(v.error || 'Request failed (' + res.status + ')');
  return v;
}
let toastTimer;
function notify(msg, err = false) {
  const t = $('toast');
  t.textContent = msg; t.classList.toggle('err', err); t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), err ? 6000 : 3500);
}
async function busy(btn, fn) {
  if (btn.classList.contains('busy')) return;
  btn.classList.add('busy'); btn.disabled = true;
  try { await fn(); } catch (e) { notify(e.message, true); }
  finally { btn.classList.remove('busy'); btn.disabled = false; syncGate(); }
}
function countTo(el, n, suffix = '') {
  const to = Number(n) || 0, from = Number(el.dataset.v || 0);
  el.dataset.v = to;
  if (reduced || from === to) { el.textContent = to + suffix; return; }
  const t0 = performance.now(), dur = 600;
  const tick = now => {
    const p = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - p, 3);
    el.textContent = Math.round(from + (to - from) * e) + suffix;
    if (p < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
const stagger = i => ` style="--i:${i}"`;

/* ---------- Flag board ---------- */
function renderBoard() {
  const base = state.last ? state.last.snapshot.flags : {};
  $('flag-board').innerHTML = Object.keys(OPTS).map(k => {
    const changed = state.draft && base[k] !== state.draft[k];
    const seg = OPTS[k].map(o => `<button type="button" data-flag="${k}" data-val="${esc(o)}" aria-pressed="${state.draft && state.draft[k] === o}">${fmt(o)}</button>`).join('');
    return `<div class="frow${changed ? ' changed' : ''}"><span class="fname">${k}</span><div class="seg" role="group" aria-label="${k}">${seg}</div><span class="fnote">${NOTE[k]}</span></div>`;
  }).join('');
  const dirty = state.last && Object.keys(OPTS).some(k => base[k] !== state.draft[k]);
  $('board-state').textContent = dirty ? 'Edited, not run yet' : 'Matches last run';
  $('run-draft').classList.toggle('primary', true);
}
$('flag-board').addEventListener('click', e => {
  const b = e.target.closest('button[data-flag]');
  if (!b || !state.draft) return;
  const k = b.dataset.flag, opts = OPTS[k];
  state.draft[k] = opts.find(o => String(o) === b.dataset.val);
  renderBoard();
});

function renderChain(r) {
  const f = r.snapshot.flags, o = r.observed;
  const rows = [
    ['checkout_v2', fmt(f.checkout_v2), f.checkout_v2 === true],
    ['payment_route', f.payment_route, f.payment_route === 'beta'],
    ['fraud_guard', fmt(f.fraud_guard), f.fraud_guard === false]
  ];
  const all = rows.every(x => x[2]);
  $('chain').innerHTML = rows.map((x, i) => `<li class="${x[2] ? 'hit' : ''}"${stagger(i)}><span>${x[0]}</span><em>${esc(x[1])}</em></li>`).join('')
    + `<li class="${o.ok ? 'ok' : 'hit'}"${stagger(3)}><span>${all ? 'All three conditions met' : 'Not all conditions met'}</span><em>${esc(o.code)}</em></li>`;
}

/* ---------- Main render ---------- */
function sourceLabel(s) { return s === 'fixture' ? 'Sample incident (synthetic)' : s === 'manual-test' ? 'Manual test on the sample app' : s === 'flagsmith-selfhosted' ? 'Self-hosted Flagsmith' : s === 'approved-local-fixture' ? 'Sample app after an approved repair' : s; }
function render(r) {
  const prev = state.last;
  state.last = r; state.draft = {...r.snapshot.flags};
  const s = r.snapshot, o = r.observed;
  $('case-source').textContent = sourceLabel(s.source);
  $('case-line').textContent = 'Identity ' + s.identity + ' · captured ' + new Date(s.captured_at).toLocaleString();
  const v = $('verdict'), next = o.ok ? 'pass' : 'fail';
  if (!prev || prev.observed.code !== o.code || v.dataset.state !== next) { v.classList.remove('flip'); void v.offsetWidth; v.classList.add('flip'); }
  v.dataset.state = next;
  $('verdict-word').textContent = o.ok ? 'Healthy' : 'Failing';
  $('verdict-code').textContent = o.code;
  $('result-msg').textContent = o.message;
  $('latency').textContent = o.latency_ms + ' ms';
  renderBoard(); renderChain(r);
  countTo($('m-runs'), r.trials.length);
  countTo($('m-size'), r.minimal_failure_sets.length ? r.minimal_failure_sets[0].length : 0);
  countTo($('m-fixes'), r.repair_candidates.filter(x => x.resolved).length);
  countTo($('m-repro'), r.reproduced ? 3 : 0, ' of 3');
  renderReplayFlags(s.flags);
  $('replay-drop').innerHTML = '<span class="drop-hint">Drop a flag here</span>';

  const a = r.root_cause_diff || {}, cmp = a.comparison || {};
  $('root-diff').innerHTML = (cmp.differences || []).map(d => `<div class="tr${d.changed ? ' changed' : ''}"><span>${esc(d.flag)}</span><span>${esc(fmt(d.healthy))}</span><span class="${d.changed ? 'f' : ''}">${esc(fmt(d.failing))}</span></div>`).join('');
  $('diff-summary').textContent = (cmp.changed_count || 0) + ' flags differ · healthy ' + ((cmp.healthy_result || {}).code || '?') + ' · captured ' + ((cmp.failing_result || {}).code || '?');
  const mins = a.minimum_repairs || [];
  $('verified-repairs').innerHTML = mins.length
    ? mins.map((f, i) => `<div class="fix"${stagger(i)}><small>Verified repair ${i + 1}</small><p>${f.changes.map(x => esc(x.flag) + ': ' + esc(fmt(x.from)) + ' → ' + esc(fmt(x.to))).join(', ')}</p><div class="res">Retested: ${esc(f.verified_result.code)}</div></div>`).join('')
    : `<p class="note">No repair to verify: ${esc(a.status || 'nothing is failing')}.</p>`;

  $('matrix-grid').innerHTML = r.trials.map((t, i) => {
    const label = t.changes.length ? t.changes.map(c => SHORT[c] || c).join(' + ') : 'baseline';
    return `<div class="cell ${t.failed ? 'fail' : 'pass'}"${stagger(i)}><span class="ix">#${String(i + 1).padStart(2, '0')}</span><span class="ch">${esc(label)}</span><span class="rs">${esc(t.code)}</span></div>`;
  }).join('');
  $('matrix-count').textContent = r.trials.length + ' runs · ' + r.trials.filter(t => t.failed).length + ' fail';
  $('minimal-list').innerHTML = r.minimal_failure_sets.length
    ? r.minimal_failure_sets.map(set => set.map(n => `<span class="chip fail">${esc(n)} = ${esc(fmt(s.flags[n]))}</span>`).join('')).join('')
    : '<span class="note">Nothing fails with these flags.</span>';
  $('repairs').innerHTML = r.repair_candidates.map((x, i) => `<div class="line"${stagger(i)}><strong class="${x.resolved ? 'ok' : 'bad'}">${x.resolved ? 'Fixes it' : 'Still fails'}</strong><span>${esc(x.change)}: ${esc(fmt(x.from))} → ${esc(fmt(x.to))} gives ${esc(x.code)}</span></div>`).join('');

  $('receipt-meta').innerHTML = [['Source', sourceLabel(s.source)], ['Identity', s.identity], ['Captured', s.captured_at], ['Reproduced', r.reproduced ? 'yes, 3 of 3' : 'no'], ['Flags captured', Object.keys(s.flags).length], ['Trial runs', r.runs]]
    .map(x => `<div><dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd></div>`).join('');
  $('json-view').textContent = JSON.stringify(r, null, 2);
}

/* ---------- Replay ---------- */
function renderReplayFlags(flags) {
  $('replay-flags').replaceChildren(...Object.entries(flags).map(([key, value]) => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'chip'; b.draggable = true; b.textContent = key + ': ' + fmt(value);
    b.addEventListener('dragstart', e => { e.dataTransfer.setData('text/plain', key); e.dataTransfer.effectAllowed = 'copy'; });
    b.addEventListener('click', () => replayBaselineFlag(key));
    return b;
  }));
}
function replayBaselineFlag(key) {
  const r = state.last;
  if (!r || !Object.hasOwn(r.snapshot.flags, key)) return;
  const from = r.snapshot.flags[key], to = r.baseline[key];
  if (from === to) { $('replay-drop').innerHTML = `<div class="before-after"><span>${esc(key)} already matches the healthy baseline. Try another flag.</span></div>`; return; }
  const flags = {...r.snapshot.flags, [key]: to};
  const trial = r.trials.find(c => Object.keys(flags).every(n => c.flags[n] === flags[n]));
  if (!trial) { $('replay-drop').innerHTML = '<div class="before-after"><span>No recorded run for that combination.</span></div>'; return; }
  $('replay-drop').innerHTML = `<div class="before-after"><span>${esc(key)}: ${esc(fmt(from))} → ${esc(fmt(to))}</span><span class="big ${trial.failed ? 'fail' : 'pass'}">${esc(trial.code)}</span><span>${trial.failed ? 'still fails' : 'recovers'}</span></div>`;
}
const drop = $('replay-drop');
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); replayBaselineFlag(e.dataTransfer.getData('text/plain')); });

/* ---------- Actions ---------- */
async function runDraft() {
  const r = await api('capture-custom', 'POST', {flags: state.draft});
  render(r.analysis); notify('Ran the checkout test: ' + r.analysis.observed.code);
}
async function capture(which) {
  const r = await api('capture-' + which, 'POST');
  render(r.analysis);
  notify(which === 'live' ? 'Captured live flag values from Flagsmith.' : 'Loaded the incident.');
}
async function runProof() {
  const r = await api('proof');
  const ok = r.status === 'sample_verified';
  $('proof-status').textContent = ok ? 'Sample verified' : 'Inconclusive';
  $('proof-status').className = 'tag ' + (ok ? 'ok' : 'bad');
  $('proof-checks').innerHTML = r.checks.map((c, i) => `<div class="line"${stagger(i)}><strong class="${c.passed ? 'ok' : 'bad'}">${c.passed ? 'Pass' : 'Fail'} · ${esc(c.name.replaceAll('_', ' '))}</strong><span>${esc(c.detail)}</span></div>`).join('');
  $('proof-witnesses').innerHTML = r.minimal_witnesses.map((w, i) => `<div class="line"${stagger(i)}><strong>${esc(w.signature.join(' + '))}</strong><span>${esc(w.removals.map(x => x.removed + ': ' + (x.passes ? 'healed' : 'still failing')).join(' · '))}</span></div>`).join('') || '<p class="note">No removal tests were established.</p>';
  $('proof-controls').innerHTML = r.negative_controls.map((c, i) => `<div class="line"${stagger(i)}><strong>${esc(c.flag)}</strong><span>Reverted on its own: failure ${c.failure_persists ? 'still reproduced' : 'disappeared'}</span></div>`).join('')
    + r.verified_repairs.map((x, i) => `<div class="line"${stagger(i + 3)}><strong class="${x.passed ? 'ok' : 'bad'}">Repair: ${esc(x.changes.map(c => c.flag).join(', '))}</strong><span>${x.passed ? 'Retest passed' : 'Retest failed'}</span></div>`).join('');
  $('proof-scope').textContent = r.scope + ' · Receipt ' + r.fingerprint + ' · Source ' + r.source;
  notify('Proof checks finished: ' + (ok ? 'verified on the sample' : 'inconclusive'), !ok);
}
async function runExternal() {
  const r = await api('external-proof');
  const rows = [
    ['Status', r.status], ['Configurations', r.configuration_count + ', three runs each'], ['Process runs', r.process_executions],
    ['Smallest failing set', r.minimal_failure_signatures.map(x => x.join(' + ')).join(' | ') || 'none'], ['Receipt hash', r.receipt_sha256]
  ];
  $('external-summary').innerHTML = rows.map((x, i) => `<div class="line"${stagger(i)}><strong>${esc(x[0])}</strong><span>${esc(x[1])}</span></div>`).join('')
    + r.minimum_repairs.map((m, i) => `<div class="line"${stagger(i + 5)}><strong class="ok">Verified repair</strong><span>${esc(m.changes.map(c => c.flag + ': ' + fmt(c.from) + ' → ' + fmt(c.to)).join(', '))} gives ${esc(m.result)}</span></div>`).join('');
  $('external-raw').textContent = JSON.stringify({receipt_sha256: r.receipt_sha256, witnesses: r.minimality_witnesses, repairs: r.minimum_repairs, limitations: r.limitations}, null, 2);
  notify('External test run complete: ' + r.status);
}
async function investigateAgent() {
  const r = await api('agent-investigate');
  const opts = r.verified_repair_options || [];
  $('agent-output').innerHTML = [`<div class="line"${stagger(0)}><strong>${esc(r.status)}</strong><span>${esc(r.observed.code)}: ${esc(r.observed.message)}</span></div>`]
    .concat(opts.map((o, i) => `<div class="line"${stagger(i + 1)}><strong class="ok">Verified option ${i + 1}</strong><span>${esc(o.changes.map(c => c.flag + ': ' + fmt(c.from) + ' → ' + fmt(c.to)).join(', '))} gives ${esc(o.verified_result.code)}</span></div>`)).join('')
    + `<details class="raw"><summary>Full trace</summary><pre>${esc(JSON.stringify(r, null, 2))}</pre></details>`;
  notify('Investigation complete. Nothing was changed.');
}
async function askModel() {
  const r = await api('agent-model');
  $('agent-output').innerHTML = `<div class="line"><strong>Local model: ${esc(r.model || 'response')}</strong><span>${esc(r.explanation || r.recommendation || JSON.stringify(r))}</span></div><details class="raw"><summary>Full response</summary><pre>${esc(JSON.stringify(r, null, 2))}</pre></details>`;
  notify('Local model answered. Nothing was changed.');
}
function syncGate() {
  const steps = {plan: !!state.plan, approve: state.approved, apply: false};
  document.querySelectorAll('#gate li').forEach(li => {
    const k = li.dataset.step, done = steps[k];
    const now = !done && (k === 'plan' || (k === 'approve' && state.plan) || (k === 'apply' && state.approved));
    li.className = done ? 'done' : now ? 'now' : '';
  });
  $('agent-approve').disabled = !state.plan || state.approved;
  $('agent-apply').disabled = !state.approved;
}
async function generatePlan() {
  const r = await api('agent-plan', 'POST', {live: $('agent-live').checked});
  state.plan = r; state.approved = false;
  $('agent-plan-title').textContent = 'Proposed: ' + r.flag + ' = ' + fmt(r.new_value);
  $('agent-plan-detail').innerHTML = [['Mode', r.live ? 'Live Flagsmith' : 'Local fixture'], ['Change', fmt(r.old_value) + ' → ' + fmt(r.new_value)], ['Identity', r.identity], ['Command', r.proposed_command], ['Risk', r.risk]]
    .map(x => `<div><dt>${esc(x[0])}</dt><dd>${esc(typeof x[1] === 'string' ? x[1] : JSON.stringify(x[1]))}</dd></div>`).join('');
  $('agent-result').textContent = 'Plan generated. Not approved. Nothing has changed.';
}
async function approvePlan() {
  if (!state.plan) throw Error('Generate a plan first');
  state.plan = await api('agent-approve', 'POST', {plan_id: state.plan.plan_id}); state.approved = true;
  $('agent-result').textContent = 'Plan approved. Nothing changes until you apply it.';
}
async function applyPlan() {
  if (!state.approved) throw Error('Approve the plan first');
  const r = await api('agent-apply', 'POST', {plan_id: state.plan.plan_id});
  state.plan = null; state.approved = false;
  render(await api('investigate'));
  $('agent-plan-title').textContent = 'Applied';
  $('agent-result').textContent = 'Applied in ' + r.mode + '. Retest: ' + r.verification_result.code + (r.verified ? ' (verified)' : ' (not verified)');
  notify('Applied and retested: ' + r.verification_result.code, !r.verified);
}
async function loadHistory() {
  try {
    const h = await api('history');
    $('history').innerHTML = h.captures.length ? h.captures.map((c, i) => `<div class="line"${stagger(i)}><strong>#${c.id} · ${esc(sourceLabel(c.source))}</strong><span>${esc(new Date(c.captured_at * 1000).toLocaleString())} · ${esc(c.identity)} <button class="btn small" data-load="${c.id}" type="button">Run these flags again</button></span></div>`).join('') : '<p class="note">No saved cases yet. Run a test and it appears here.</p>';
  } catch (e) { $('history').innerHTML = '<p class="note">History unavailable: ' + esc(e.message) + '</p>'; }
}
$('history').addEventListener('click', e => {
  const b = e.target.closest('button[data-load]');
  if (b) busy(b, async () => { const snap = await api('history/' + b.dataset.load); state.draft = {...snap.flags}; await runDraft(); navigate('overview'); });
});

/* ---------- Connect ---------- */
function renderConnect() {
  const h = state.health || {};
  $('connect-status').innerHTML = [['Rootnote server', h.ok ? 'reachable' : 'not reachable'], ['Version', h.version || 'unknown'], ['Flagsmith environment key', h.live_configured ? 'set on the server' : 'not set'], ['Writes to Flagsmith', h.live_writes_enabled ? 'enabled on the server' : 'disabled (read-only)']]
    .map(x => `<div><dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd></div>`).join('');
  $('conn-dot').classList.toggle('on', !!h.live_configured);
  $('conn-text').textContent = h.live_configured ? 'Flagsmith key set' : 'Sample mode';
  $('agent-live').disabled = !h.live_writes_enabled;
}

/* ---------- Navigation, theme ---------- */
const PAGES = ['overview','replay','diff','matrix','proof','adapter','agent','receipt','connect'];
function navigate(page, fromHash) {
  if (!PAGES.includes(page)) page = 'overview';
  document.querySelectorAll('.page').forEach(e => e.classList.toggle('hidden', e.id !== page));
  document.querySelectorAll('.step').forEach(e => {
    const on = e.dataset.page === page;
    if (on) { e.setAttribute('aria-current', 'page'); e.scrollIntoView({inline:'center', block:'nearest'}); } else e.removeAttribute('aria-current');
  });
  if (!fromHash && location.hash !== '#' + page) history.replaceState(null, '', '#' + page);
  if (page === 'receipt') loadHistory();
  window.scrollTo({top:0});
}
document.querySelectorAll('.step').forEach(e => e.addEventListener('click', () => navigate(e.dataset.page)));
window.addEventListener('hashchange', () => navigate(location.hash.slice(1), true));

function effectiveTheme() { const t = document.documentElement.dataset.theme; return t || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); }
function syncThemeLabel() { $('theme-label').textContent = effectiveTheme() === 'dark' ? 'Light' : 'Dark'; }
$('theme-toggle').addEventListener('click', () => {
  const next = effectiveTheme() === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('rootnote-theme', next); } catch (_) {}
  syncThemeLabel();
});
try { const t = localStorage.getItem('rootnote-theme'); if (t) document.documentElement.dataset.theme = t; } catch (_) {}
syncThemeLabel();

/* ---------- Wire up ---------- */
$('run-draft').onclick = e => busy(e.currentTarget, runDraft);
$('load-incident').onclick = e => busy(e.currentTarget, () => capture('demo'));
$('load-healthy').onclick = async () => { const b = await api('baseline'); state.draft = {...b.flags}; renderBoard(); notify('Healthy baseline set. Press Run checkout test.'); };
$('run-replay').onclick = e => busy(e.currentTarget, async () => {
  const r = await api('investigate'); render(r);
  $('replay-output').innerHTML = [['Status', r.reproduced ? 'Reproduced 3 of 3' : 'Did not reproduce'], ['Captured result', r.snapshot.observed_result.code], ['Replay result', r.observed.code], ['Flags', Object.entries(r.snapshot.flags).map(([k, v]) => k + '=' + fmt(v)).join(', ')]]
    .map(x => `<div><dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd></div>`).join('');
});
$('run-analysis').onclick = e => busy(e.currentTarget, async () => { render(await api('investigate')); notify('Matrix recomputed from real test executions.'); });
$('run-proof').onclick = e => busy(e.currentTarget, runProof);
$('run-external').onclick = e => busy(e.currentTarget, runExternal);
$('agent-investigate').onclick = e => busy(e.currentTarget, investigateAgent);
$('agent-model').onclick = e => busy(e.currentTarget, askModel);
$('agent-plan').onclick = e => busy(e.currentTarget, generatePlan);
$('agent-approve').onclick = e => busy(e.currentTarget, approvePlan);
$('agent-apply').onclick = e => busy(e.currentTarget, applyPlan);
$('capture-live').onclick = e => busy(e.currentTarget, async () => {
  try { await capture('live'); $('connect-result').textContent = 'Captured. Open the case to see the result.'; }
  catch (err) { $('connect-result').textContent = 'Could not capture: ' + err.message; throw err; }
});
$('export-test').onclick = () => { location.href = '/api/regression-test'; };
$('refresh-history').onclick = e => busy(e.currentTarget, loadHistory);
async function copyText(btn, text) {
  const old = btn.textContent;
  try { await navigator.clipboard.writeText(text); btn.textContent = 'Copied'; } catch (_) { btn.textContent = 'Copy failed'; }
  setTimeout(() => { btn.textContent = old; }, 1600);
}
$('copy-json').onclick = e => copyText(e.currentTarget, JSON.stringify(state.last, null, 2));
$('copy-setup').onclick = e => copyText(e.currentTarget, $('setup-code').textContent);
$('download-report').onclick = () => {
  const blob = new Blob([JSON.stringify(state.last, null, 2)], {type:'application/json'}), a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'rootnote-incident-report.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
};

(async function init() {
  navigate(location.hash.slice(1) || 'overview', true);
  try {
    state.health = await api('health'); renderConnect();
    render(await api('investigate'));
  } catch (e) {
    $('case-source').textContent = 'Server unreachable';
    $('verdict-word').textContent = 'Offline';
    notify('Cannot reach the Rootnote server: ' + e.message, true);
  }
  syncGate();
})();
