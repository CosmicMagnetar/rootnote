"""Generic executable-test adapter with falsifiable counterfactual analysis.

Only run scenario files authored by the developer. Command arrays are executed
without a shell and receive candidate flags in ROOTNOTE_FLAGS_JSON.
"""
from __future__ import annotations
from itertools import combinations, product
from pathlib import Path
import hashlib, json, os, subprocess

class AdapterError(ValueError): pass


def read_scenario(path):
    p=Path(path).resolve()
    data=json.loads(p.read_text())
    if data.get('schema_version')!=1:raise AdapterError('Unsupported scenario schema')
    healthy=data.get('healthy');failing=data.get('failing')
    if not isinstance(healthy,dict) or not isinstance(failing,dict) or set(healthy)!=set(failing) or not healthy:
        raise AdapterError('Healthy and failing flag objects must have identical nonempty keys')
    if len(healthy)>8:raise AdapterError('At most 8 flags for exhaustive investigation')
    if any(not isinstance(k,str) or not k or not isinstance(v,(bool,str,int,float)) or type(v)!=type(failing[k]) for k,v in healthy.items()):
        raise AdapterError('Invalid flag names or values')
    cmd=data.get('command')
    if not isinstance(cmd,list) or not cmd or not all(isinstance(a,str) and a and len(a)<1000 for a in cmd):
        raise AdapterError('Command must be nonempty argv strings')
    timeout=data.get('timeout_seconds',5)
    if type(timeout) not in (int,float) or not 0<timeout<=30:raise AdapterError('timeout_seconds must be 0..30')
    repeats=data.get('repeats',3)
    if type(repeats) is not int or not 1<=repeats<=10:raise AdapterError('repeats must be 1..10')
    max_trials=data.get('max_trials',128)
    if type(max_trials) is not int or not 1<=max_trials<=256:raise AdapterError('max_trials must be 1..256')
    return data


def project_root(path):
    path=Path(path).resolve()
    return path.parent.parent if path.parent.name in ('adapters','scenarios') else path.parent


def run_case(scenario,flags,*,cwd):
    env={**os.environ,'ROOTNOTE_FLAGS_JSON':json.dumps(flags,sort_keys=True)}
    for name,value in flags.items():
        key=''.join(c if c.isalnum() else '_' for c in str(name)).upper()
        env['ROOTNOTE_FLAG_'+key]=json.dumps(value) if isinstance(value,bool) else str(value)
    try:
        proc=subprocess.run(scenario['command'],cwd=str(cwd),env=env,text=True,capture_output=True,
                            timeout=scenario.get('timeout_seconds',5),check=False)
    except (subprocess.TimeoutExpired,OSError) as exc:
        return {'ok':False,'code':'RUNNER_ERROR','valid':False,'detail':str(exc)[:300]}
    if proc.returncode!=0:
        return {'ok':False,'code':'RUNNER_ERROR','valid':False,'detail':f'Exit {proc.returncode}: {proc.stderr[-200:]}'}
    try:
        data=json.loads(proc.stdout.strip())
    except (ValueError,TypeError):
        return {'ok':False,'code':'INVALID_OUTPUT','valid':False,'detail':'Command must print one JSON object to stdout'}
    if not isinstance(data,dict) or type(data.get('ok')) is not bool:
        return {'ok':False,'code':'INVALID_OUTPUT','valid':False,'detail':'JSON requires boolean ok'}
    return {'ok':data['ok'],'code':str(data.get('code','UNKNOWN'))[:100],'valid':True,
            'detail':str(data.get('message',''))[:300]}


def analyze_scenario(path, *, identities=None):
    """Only prove conditional minimality inside an explicitly bounded tested space."""
    path=Path(path).resolve(); scenario=read_scenario(path)
    healthy=dict(scenario['healthy']); failing=dict(scenario['failing'])
    if identities is not None:
        from flagsmith_capture import capture_flags
        healthy=capture_flags(identities[0],healthy)
        failing=capture_flags(identities[1],failing)
    changed=[k for k in healthy if healthy[k]!=failing[k]]
    total=2**len(changed)
    if total>scenario.get('max_trials',128):raise AdapterError(f'{total} combinations exceed configured trial budget')
    root=project_root(path)
    def repeated(cfg):
        runs=[run_case(scenario,cfg,cwd=root) for _ in range(scenario.get('repeats',3))]
        valid=all(r['valid'] for r in runs)
        stable=valid and len({(r['ok'],r['code']) for r in runs})==1
        return {'ok':runs[0]['ok'] if stable else None,'code':runs[0]['code'] if stable else 'INCONCLUSIVE',
                'stable':stable,'runs':runs}
    baseline=repeated(healthy); original=repeated(failing)
    trials=[]
    for n in range(len(changed)+1):
        for subset in combinations(changed,n):
            cfg=dict(healthy);cfg.update({k:failing[k] for k in subset})
            res=repeated(cfg)
            trials.append({'changes':list(subset),'flags':cfg,'result':res['code'],
                           'failed':res['ok'] is False if res['stable'] else None,'stable':res['stable']})
    for trial in trials:
        trial['reproduces_incident'] = (
            trial['failed'] is True and trial['result'] == original['code']
        ) if trial['stable'] and original['stable'] else None
    endpoints_match = all(
        trial['result'] == observed['code'] and trial['failed'] is (not observed['ok'])
        for trial, observed in ((trials[0], baseline), (trials[-1], original))
    )
    stable=all(t['stable'] for t in trials) and baseline['stable'] and original['stable'] and endpoints_match
    usable=stable and baseline['ok'] is True and original['ok'] is False
    minimal=[]
    if usable:
        for trial in trials:
            if trial['reproduces_incident'] and not any(set(prev).issubset(set(trial['changes'])) for prev in minimal):
                minimal.append(trial['changes'])
    repairs=[]
    if usable:
        for n in range(1,len(changed)+1):
            for subset in combinations(changed,n):
                cfg=dict(failing);cfg.update({k:healthy[k] for k in subset})
                res=next((t for t in trials if t['flags']==cfg),None)
                if res and res['failed'] is False:
                    repairs.append({'changes':[{'flag':k,'from':failing[k],'to':healthy[k]} for k in subset],
                                    'flags':cfg,'result':res['result']})
            if repairs:break
    witnesses=[]
    if usable:
        for keys in minimal:
            sig=next(t for t in trials if set(t['changes'])==set(keys))
            removals=[]
            for key in keys:
                reduced=set(keys)-{key}
                test=next(t for t in trials if set(t['changes'])==reduced)
                removals.append({'flag':key,'heals':test['failed'] is False,
                                 'reproduces_incident':test['reproduces_incident']})
            witnesses.append({'signature':keys,'fails':sig['reproduces_incident'],'removals':removals,
                              'minimality_checked':all(x['reproduces_incident'] is False for x in removals)})
    status='verified_in_test_space' if usable and repairs and all(w['minimality_checked'] for w in witnesses) else 'inconclusive'
    receipt={'schema_version':1,'name':scenario.get('name','Unnamed scenario'),'status':status,
        'scope':'Executed external acceptance-test command; conditional evidence limited to enumerated flag states',
        'scenario_file':str(path),'healthy':healthy,'failing':failing,'healthy_result':baseline,
        'failing_result':original,'changed_flags':changed,'minimal_failure_signatures':minimal,
        'minimum_repairs':repairs,'minimality_witnesses':witnesses,'trials':trials,
        'configuration_count':len(trials),'process_executions':(len(trials)+2)*scenario.get('repeats',3),
        'limitations':['Does not prove causality outside supplied test and configurations',
                       'A passing regression test is not production safety verification',
                       'External command is trusted developer-supplied executable code']}
    if identities is not None:
        receipt['snapshot_source']='flagsmith-identity-api'
    receipt['receipt_sha256']=hashlib.sha256(json.dumps({k:v for k,v in receipt.items() if k not in ('scenario_file','receipt_sha256')},sort_keys=True).encode()).hexdigest()
    return receipt


def generate_regression(scenario_path,receipt,*,test_path=None):
    """Regression only invokes configured test adapter; original failure is an expected failing condition."""
    if receipt['status']!='verified_in_test_space':raise AdapterError('Cannot generate a verified test from inconclusive evidence')
    scenario=Path(scenario_path).resolve()
    scenario_expression=f"Path({str(scenario)!r})"
    if test_path is not None:
        relative=os.path.relpath(scenario,Path(test_path).resolve().parent)
        scenario_expression=f"Path(__file__).resolve().parent / {relative!r}"
    return """# Generated Rootnote regression evidence for external acceptance-test adapter.
import unittest
from adapter import read_scenario, run_case
from pathlib import Path
SCENARIO = %s
ROOT = SCENARIO.parent.parent if SCENARIO.parent.name in ("adapters", "scenarios") else SCENARIO.parent
FAILING = %r
INCIDENT_CODE = %r
HEALTHY = %r
REPAIRS = %r
class RootnoteIncidentRegression(unittest.TestCase):
    def test_original_failure_is_reproducible(self):
        r=run_case(read_scenario(SCENARIO),FAILING,cwd=ROOT)
        self.assertTrue(r["valid"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], INCIDENT_CODE)
    def test_healthy_reference_passes(self):
        r=run_case(read_scenario(SCENARIO),HEALTHY,cwd=ROOT)
        self.assertTrue(r["valid"] and r["ok"])
    def test_verified_repairs_pass(self):
        for f in REPAIRS:
            with self.subTest(f=f):
                r=run_case(read_scenario(SCENARIO),f,cwd=ROOT)
                self.assertTrue(r["valid"] and r["ok"])
""" % (scenario_expression,receipt['failing'],receipt['failing_result']['code'],receipt['healthy'],[r['flags'] for r in receipt['minimum_repairs']])
