"""Evidence ensemble: deterministic, inspectable checks; not LLM votes."""
from __future__ import annotations
from itertools import combinations
import hashlib
import json
from engine import BASELINE, checkout, investigate, validate_flags, verify_repairs


def proof_report(snapshot: dict, *, runner=checkout, healthy=None, repeats=3) -> dict:
    """Evaluate multiple falsifiable claims about a captured sample incident.

    runner is injectable so a third-party acceptance-test adapter can be supplied.
    The underlying root-cause search is valid ONLY for the bundled 4-flag app.
    """
    if not 1 <= repeats <= 20:
        raise ValueError('repeats must be in 1..20')
    failing = validate_flags(dict(snapshot['flags']))
    baseline = validate_flags(dict(healthy or BASELINE))
    def run(cfg):
        result = runner(dict(cfg))
        if not isinstance(result, dict) or not isinstance(result.get('ok'),bool):
            raise ValueError('runner must return an object containing boolean ok')
        return result
    results = [run(failing) for _ in range(repeats)]
    codes = [r.get('code') for r in results]
    reliable = all(not r['ok'] for r in results) and len(set(codes))==1
    healthy_result = run(baseline)
    baseline_passes = bool(healthy_result['ok'])
    analysis = investigate(snapshot) if runner is checkout else None
    minimum = analysis['minimal_failure_sets'] if analysis else []
    changed = [k for k in failing if failing[k]!=baseline[k]]
    witnesses=[]
    minimal_confirmed=False
    if minimum and reliable and baseline_passes:
        # For each reported minimal failure signature prove removing ANY member heals it.
        for signature in minimum:
            full=dict(baseline)
            for key in signature:full[key]=failing[key]
            full_result=run(full)
            removals=[]
            for removed in signature:
                trial=dict(full);trial[removed]=baseline[removed]
                out=run(trial)
                removals.append({'removed':removed,'passes':out['ok'],'code':out.get('code')})
            witnesses.append({'signature':signature,'fails':not full_result['ok'],
                              'each_removal_heals':all(t['passes'] for t in removals),
                              'removals':removals})
        minimal_confirmed=all(w['fails'] and w['each_removal_heals'] for w in witnesses)
    # Negative controls: altering an unrelated changed flag must not be necessary
    # for at least one observed minimal failure signature.
    outside=set(changed)-set().union(*(set(m) for m in minimum)) if minimum else set()
    controls=[]
    if minimum:
        for ignored in sorted(outside):
            cfg=dict(failing);cfg[ignored]=baseline[ignored]
            r=run(cfg)
            controls.append({'flag':ignored,'reverted_value':baseline[ignored],
                             'failure_persists':not r['ok'],'code':r.get('code')})
    controls_pass=bool(minimum) and all(c['failure_persists'] for c in controls)
    verified=verify_repairs(snapshot,baseline) if runner is checkout else {'minimum_repairs':[]}
    repairs=[]
    for repair in verified['minimum_repairs']:
        result=run(repair['configuration'])
        repairs.append({'changes':repair['changes'],'passed':result['ok'],'code':result.get('code')})
    repairs_pass=bool(repairs) and all(r['passed'] for r in repairs)
    checks=[
      {'name':'repeatable_failure','passed':reliable,'detail':f'{sum(not r["ok"] for r in results)}/{repeats} failing replays; observed codes {codes}'},
      {'name':'healthy_control','passed':baseline_passes,'detail':f'Healthy baseline: {healthy_result.get("code","unknown")}'},
      {'name':'minimality_witnesses','passed':minimal_confirmed,'detail':f'{len(witnesses)} signatures; each member removal individually tested'},
      {'name':'irrelevant_change_control','passed':controls_pass,'detail':f'{len(controls)} unrelated changed flags tested; zero is vacuously satisfied only with a signature'},
      {'name':'repair_retest','passed':repairs_pass,'detail':f'{sum(r["passed"] for r in repairs)}/{len(repairs)} minimum repairs passed'},
    ]
    status='sample_verified' if all(c['passed'] for c in checks) else 'inconclusive'
    fingerprint=hashlib.sha256(json.dumps({'failing':failing,'baseline':baseline,'codes':codes},sort_keys=True).encode()).hexdigest()[:16]
    return {'status':status,'scope':'Deterministic 4-flag sample app; NOT a production root-cause proof',
            'source':snapshot.get('source','unknown'),'fingerprint':fingerprint,
            'checks':checks,'minimal_witnesses':witnesses,'negative_controls':controls,
            'verified_repairs':repairs,'distinct_diagnostics':5,
            'note':'This is an ensemble of independent test questions, not independent models. A shared deterministic runner means checks are not statistically independent.'}
