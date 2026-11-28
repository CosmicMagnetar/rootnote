"""Evidence-first tool-using investigation and an explicit two-step approval gate.

By default plans are READ-ONLY. Changes to remote Flagsmith may only happen on a
loopback API, with ROOTNOTE_ALLOW_LIVE_WRITES=1, an authenticated CLI, and a
freshly approved single-operation plan. The demo always writes local fixture only.
"""
from __future__ import annotations
import json, os, secrets, subprocess, time, urllib.request
from dataclasses import dataclass
from engine import BASELINE, checkout, complete_investigation, record, validate_flags

ALLOWED_FLAGS = frozenset(BASELINE)
PLANS = {}
LIFETIME = 300


def investigate_incident(snapshot: dict) -> dict:
    """Real tool execution: reproduce -> search -> choose minimum verified repair."""
    result = complete_investigation(snapshot)
    diff = result['root_cause_diff']
    repairs = diff['minimum_repairs']
    steps = [
        {'tool':'checkout', 'result':result['observed']['code']},
        {'tool':'compare_states', 'result':f"{diff['comparison']['changed_count']} differences"},
        {'tool':'verify_repairs', 'result':f"{len(repairs)} tested minimum repairs"},
    ]
    status = 'fix_available' if result['reproduced'] and repairs else 'inconclusive'
    first = repairs[0]['changes'] if status == 'fix_available' else []
    return {
        'status':status, 'observed':result['observed'],
        'source':snapshot['source'], 'identity':snapshot['identity'],
        'minimal_failure_sets':result['minimal_failure_sets'],
        'verified_repair_options':repairs, 'suggested_changes':first,
        'tool_trace':steps,
        'explanation':('The local checkout test failed. A minimal flag reversion was rerun and passed. '
          'Approve only after reviewing its effect on other identities.' if status == 'fix_available'
          else 'No reproducible failure with a proven minimal repair was found.'),
        'scope':'Deterministic sample checkout; not production-wide causality',
        'model_used':False,
    }


def create_plan(snapshot:dict, *, live:bool=False):
    finding=investigate_incident(snapshot)
    if finding['status']!='fix_available':
        raise ValueError('No verified repair is available')
    fix=finding['suggested_changes']
    if len(fix)!=1: raise ValueError('Only one-flag repairs can be applied automatically')
    edit=fix[0]
    plan_id=secrets.token_urlsafe(20)
    plan={'plan_id':plan_id,'created':int(time.time()),'approved':False,
          'live':live,'identity':snapshot['identity'], 'source':snapshot['source'],
          'flag':edit['flag'],'old_value':edit['from'],'new_value':edit['to'],
          'snapshot_fingerprint':json.dumps(snapshot['flags'],sort_keys=True),
          'risk':'Only a local fixture is changed by default. Live flag updates can affect other identities.',
          'proposed_command':_command(edit['flag'],edit['to'])}
    PLANS[plan_id]=plan
    return public_plan(plan)


def _command(flag,value):
    if flag not in ALLOWED_FLAGS:raise ValueError('Unsupported flag')
    if isinstance(value,bool): return ['flagsmith','flag','update',flag, '--enable' if value else '--disable', '--no-input','--json']
    if flag=='payment_route' and value in ('stable','beta'):
        return ['flagsmith','flag','update',flag,'--value',value,'--type','unicode','--no-input','--json']
    raise ValueError('Unsupported remote config update')


def public_plan(plan):
    return {k:v for k,v in plan.items() if k not in ('snapshot_fingerprint','created')}


def approve_plan(plan_id, snapshot):
    p=_get_plan(plan_id)
    if json.dumps(snapshot['flags'],sort_keys=True)!=p['snapshot_fingerprint']:
        raise ValueError('Snapshot changed. Create a new plan.')
    p['approved']=True
    return public_plan(p)


def _get_plan(plan_id):
    p=PLANS.get(plan_id)
    if not p:raise ValueError('Unknown plan')
    if time.time()-p['created']>LIFETIME:
        PLANS.pop(plan_id,None)
        raise ValueError('Plan expired; create a new plan')
    return p


def apply_plan(plan_id, snapshot):
    p=_get_plan(plan_id)
    if not p['approved']:raise ValueError('Explicit approval required')
    if json.dumps(snapshot['flags'],sort_keys=True)!=p['snapshot_fingerprint']:
        raise ValueError('Snapshot changed; refusing stale plan')
    if snapshot['flags'][p['flag']]!=p['old_value']:
        raise ValueError('Original flag value differs; refusing write')
    if p['live']:
        if snapshot['source']!='flagsmith-selfhosted':
            raise ValueError('Live write requires a live Flagsmith snapshot')
        if os.getenv('ROOTNOTE_ALLOW_LIVE_WRITES')!='1':
            raise ValueError('Live writes disabled; set ROOTNOTE_ALLOW_LIVE_WRITES=1 explicitly')
        base=os.getenv('FLAGSMITH_API_BASE','')
        if not any(base.startswith(pfx) for pfx in ('http://127.0.0.1:','http://localhost:')):
            raise ValueError('Live writes restricted to loopback Flagsmith demo instances')
        completed=subprocess.run(p['proposed_command'],capture_output=True,text=True,timeout=20,check=False)
        if completed.returncode!=0:
            raise ValueError('Flagsmith CLI update failed (redacted); inspect CLI credentials and feature type')
        # Read back through same self-hosted server used by the original snapshot.
        from server import read_flagsmith
        new_snapshot=read_flagsmith()
        if new_snapshot['flags'][p['flag']]!=p['new_value']:
            raise ValueError('Flagsmith read-back did not confirm the new value')
    else:
        new_values=dict(snapshot['flags'])
        new_values[p['flag']]=p['new_value']
        new_snapshot=record(validate_flags(new_values),source='approved-local-fixture',identity=snapshot['identity'])
    p['approved']=False
    PLANS.pop(plan_id,None)
    return {'applied':True,'mode':'live-flagsmith' if p['live'] else 'local-fixture',
            'flag':p['flag'],'before':p['old_value'],'after':p['new_value'],
            'verified':checkout(new_snapshot['flags'])['ok'],
            'verification_result':checkout(new_snapshot['flags']), 'snapshot':new_snapshot}


def model_assisted_explanation(snapshot:dict, *, ask=None):
    """Optional local LLM decision assistant. No remote key or untrusted writes.

    The LLM can suggest an index into VERIFIED repairs, but cannot invent a
    repair or modify the environment. Tool execution happens before and after.
    """
    from urllib.parse import urlparse
    base=os.getenv('ROOTNOTE_OLLAMA_URL','http://127.0.0.1:11434')
    parsed=urlparse(base)
    if parsed.scheme!='http' or parsed.hostname not in ('localhost','127.0.0.1'):
        raise ValueError('Only local Ollama is supported for model-assisted analysis')
    finding=investigate_incident(snapshot)
    repairs=finding['verified_repair_options']
    if not repairs:
        return {'status':'inconclusive','model_used':False,'reason':'No verified repair to consider'}
    tool_evidence={'failure':finding['observed']['code'],
                   'minimum_sets':finding['minimal_failure_sets'],
                   'repair_choices':[{ 'index':i,'changes':r['changes'],
                                      'verified_result':r['verified_result']['code']} for i,r in enumerate(repairs)]}
    prompt=('You are a debugging assistant. Use only this verified JSON evidence. '
            'Explain a safe choice in one short sentence and select one of the supplied indices. '
            'Never say a change is production safe. Output ONLY JSON with keys '
            '"selected_index" (integer) and "rationale" (string). '
            +json.dumps(tool_evidence))
    if ask:
        raw=ask(prompt)
    else:
        req=urllib.request.Request(base.rstrip('/')+'/api/generate',
            data=json.dumps({'model':os.getenv('ROOTNOTE_OLLAMA_MODEL','llama3.2'),
                'prompt':prompt,'stream':False,'format':'json',
                'options':{'temperature':0}}).encode(),
            headers={'Content-Type':'application/json'},method='POST')
        with urllib.request.urlopen(req,timeout=40) as response:
            raw=json.load(response)['response']
    data=json.loads(raw) if isinstance(raw,str) else raw
    idx=data.get('selected_index')
    if not isinstance(idx,int) or isinstance(idx,bool) or not 0<=idx<len(repairs):
        raise ValueError('Model chose an unverified repair; discarded')
    return {'model_used':True, 'model':os.getenv('ROOTNOTE_OLLAMA_MODEL','llama3.2'),
            'selected_index':idx, 'verified_repair':repairs[idx],
            'rationale':str(data.get('rationale',''))[:600],
            'boundary':'Only selects among tested repairs; no writes; explicit human approval required',
            'tool_evidence':tool_evidence}
